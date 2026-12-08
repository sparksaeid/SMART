"""Submit a backtest: snapshot, coverage, cache, limits, queue."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from fastapi import Request
from smart_core.config import Settings
from smart_core.errors import AppError, ErrorCode
from smart_marketdata.service import CoverageService
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from smart_api.audit import write_audit
from smart_api.models.backtest import BacktestRun
from smart_api.models.strategy import StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.schemas.backtest import BacktestRequest
from smart_api.services.backtest_cache import CoverageGate, prepare_submission
from smart_api.services.backtest_limits import check_limits
from smart_api.services.backtest_preflight import (
    PreflightError,
    build_snapshot,
    build_snapshot_for_version,
)
from smart_api.services.backtest_queue import BacktestQueue
from smart_api.services.backtest_service import create_run
from smart_api.services.data_coverage import DEFAULT_BROKER
from smart_api.services.upgrade import migrate_params


@dataclass(frozen=True, slots=True)
class SubmitOutcome:
    run: BacktestRun
    cached: bool


async def submit_backtest(
    session: AsyncSession,
    user: User,
    payload: BacktestRequest,
    *,
    settings: Settings,
    queue: BacktestQueue,
    request: Request | None = None,
    now: datetime | None = None,
    version_id: UUID | None = None,
) -> SubmitOutcome:
    current = now or datetime.now(UTC)
    instance = await session.scalar(
        select(StrategyInstance)
        .options(
            selectinload(StrategyInstance.strategy_version).selectinload(StrategyVersion.strategy)
        )
        .where(
            StrategyInstance.id == payload.instance_id,
            StrategyInstance.user_id == user.id,
        )
    )
    if instance is None:
        raise AppError(ErrorCode.NOT_FOUND, "Instance not found", status_code=404)

    pinned = instance.strategy_version
    try:
        if version_id is not None and version_id != pinned.id:
            candidate = await session.scalar(
                select(StrategyVersion)
                .options(selectinload(StrategyVersion.strategy))
                .where(StrategyVersion.id == version_id)
            )
            if candidate is None:
                raise AppError(ErrorCode.NOT_FOUND, "Version not found", status_code=404)
            params = migrate_params(
                dict(instance.params),
                candidate.params_schema,
                candidate.defaults,
            )
            snapshot = build_snapshot_for_version(
                instance, pinned, candidate, params, payload, now=current
            )
        else:
            snapshot = build_snapshot(instance, pinned, payload, now=current)
    except PreflightError as exc:
        raise AppError(ErrorCode.VALIDATION_ERROR, str(exc), status_code=422) from exc
    except AppError:
        raise
    except Exception as exc:
        raise AppError(
            ErrorCode.VALIDATION_ERROR, "parameter migration failed", status_code=422
        ) from exc
    if len(snapshot.symbols) != 1:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "One symbol per backtest is supported in this release",
            status_code=422,
            details={"reason": "single_symbol_only", "symbols": snapshot.symbols},
        )

    plan = prepare_submission(
        snapshot,
        CoverageService(settings.data_dir, broker=DEFAULT_BROKER),
    )
    if not plan.queued or plan.cache_key is None:
        raise _coverage_error(plan.coverage)

    cached = await _cached_run(session, user.id, plan.cache_key)
    if cached is not None:
        return SubmitOutcome(cached, True)

    decision = await check_limits(
        session,
        user,
        settings,
        start=payload.start,
        end=payload.end,
        now=current,
    )
    if not decision.allowed:
        raise AppError(
            ErrorCode.CONFLICT,
            "Backtest limit reached",
            status_code=409,
            details={"reason": decision.reason},
        )

    run, created = await create_run(
        session,
        user,
        snapshot,
        cache_key=plan.cache_key,
        idempotency_key=payload.idempotency_key,
        data_version=plan.coverage.data_version,
    )
    if not created:
        return SubmitOutcome(run, False)

    try:
        await queue.enqueue(run.id, snapshot.model_dump(mode="json"))
    except Exception as exc:
        run.status = "failed"
        run.error = "Could not queue backtest job"
        await session.commit()
        raise AppError(
            ErrorCode.INTERNAL_ERROR,
            "Could not queue the backtest",
            status_code=503,
        ) from exc

    await write_audit(
        session,
        actor_id=user.id,
        action="backtest.submitted",
        entity="backtest_run",
        entity_id=str(run.id),
        diff={"cache_key": plan.cache_key},
        request=request,
    )
    await session.commit()
    return SubmitOutcome(run, False)


async def _cached_run(
    session: AsyncSession,
    user_id: UUID,
    cache_key: str,
) -> BacktestRun | None:
    return await session.scalar(
        select(BacktestRun)
        .where(
            BacktestRun.user_id == user_id,
            BacktestRun.cache_key == cache_key,
            BacktestRun.status == "done",
        )
        .order_by(BacktestRun.finished_at.desc().nullslast())
        .limit(1)
    )


def _coverage_error(gate: CoverageGate) -> AppError:
    details: dict[str, object] = {"reason": gate.reason or "insufficient_coverage"}
    failure = gate.failure
    if failure is not None:
        details.update(
            {
                "symbol": failure.symbol,
                "timeframe": failure.timeframe.value,
                "available_from": (
                    failure.available_start.isoformat() if failure.available_start else None
                ),
                "available_to": (
                    failure.available_end.isoformat() if failure.available_end else None
                ),
            }
        )
    return AppError(
        ErrorCode.VALIDATION_ERROR,
        "Backtest period is outside available data",
        status_code=422,
        details=details,
    )
