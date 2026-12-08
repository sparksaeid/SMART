"""Plan and submit two backtests that differ only by strategy version."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from smart_core.config import Settings
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from smart_api.models.backtest import BacktestRun
from smart_api.models.strategy import StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.schemas.backtest import BacktestRequest, BacktestSnapshot
from smart_api.schemas.backtest_compare import MetricDelta
from smart_api.schemas.versioning import CompareVersionsRequest
from smart_api.services.backtest_cache import cache_key
from smart_api.services.backtest_compare import compare_summaries
from smart_api.services.backtest_queue import BacktestQueue
from smart_api.services.backtest_submit import SubmitOutcome, submit_backtest
from smart_api.services.version_diff import latest_compatible


class CompareVersionError(RuntimeError):
    """The instance has no comparable update or usable period."""


@dataclass(frozen=True, slots=True)
class VersionPair:
    current: BacktestSnapshot
    candidate: BacktestSnapshot
    current_key: str
    candidate_key: str


@dataclass(frozen=True, slots=True)
class CompareOutcome:
    current: SubmitOutcome
    candidate: SubmitOutcome


def plan_pair(
    base: BacktestSnapshot,
    current: StrategyVersion,
    candidate: StrategyVersion,
    *,
    current_params: dict[str, Any],
    candidate_params: dict[str, Any],
    data_version: str,
) -> VersionPair:
    current_snapshot = base.model_copy(
        update={
            "strategy": base.strategy.model_copy(
                update={"version": current.version, "params": current_params}
            ),
            "content_hash": current.content_hash,
        }
    )
    candidate_snapshot = base.model_copy(
        update={
            "strategy": base.strategy.model_copy(
                update={"version": candidate.version, "params": candidate_params}
            ),
            "content_hash": candidate.content_hash,
        }
    )
    current_key = cache_key(current_snapshot, data_version=data_version)
    candidate_key = cache_key(candidate_snapshot, data_version=data_version)
    return VersionPair(current_snapshot, candidate_snapshot, current_key, candidate_key)


def compare_results(
    first: dict[str, Any],
    second: dict[str, Any],
) -> dict[str, MetricDelta]:
    return compare_summaries(first, second)


def _snapshot_request(
    instance: StrategyInstance,
    snapshot: dict[str, Any],
    *,
    key: str,
) -> BacktestRequest:
    return BacktestRequest.model_validate(
        {
            "instance_id": instance.id,
            "symbols": snapshot["symbols"],
            "timeframe": snapshot["timeframe"],
            "start": snapshot["start"],
            "end": snapshot["end"],
            "initial_balance": snapshot.get("initial_balance", "10000"),
            "leverage": snapshot.get("leverage", 100),
            "risk_percent": snapshot.get("risk_percent", "1"),
            "idempotency_key": key,
        }
    )


async def _base_request(
    session: AsyncSession,
    user: User,
    instance: StrategyInstance,
    payload: CompareVersionsRequest,
    *,
    key: str,
) -> BacktestRequest:
    if payload.start is not None and payload.end is not None:
        return BacktestRequest(
            instance_id=instance.id,
            symbols=list(instance.symbols),
            timeframe=instance.timeframe,
            start=payload.start,
            end=payload.end,
            idempotency_key=key,
        )
    run = await session.scalar(
        select(BacktestRun)
        .where(
            BacktestRun.user_id == user.id,
            BacktestRun.strategy_instance_id == instance.id,
            BacktestRun.request_snapshot.is_not(None),
        )
        .order_by(BacktestRun.created_at.desc())
        .limit(1)
    )
    if run is None or not run.request_snapshot:
        raise CompareVersionError("no_previous_run")
    return _snapshot_request(instance, dict(run.request_snapshot), key=key)


async def compare_versions(
    session: AsyncSession,
    user: User,
    instance_id: UUID,
    payload: CompareVersionsRequest,
    *,
    settings: Settings,
    queue: BacktestQueue,
    now: datetime | None = None,
) -> CompareOutcome:
    instance = await session.scalar(
        select(StrategyInstance)
        .options(
            selectinload(StrategyInstance.strategy_version).selectinload(StrategyVersion.strategy)
        )
        .where(
            StrategyInstance.id == instance_id,
            StrategyInstance.user_id == user.id,
        )
    )
    if instance is None:
        raise LookupError("instance not found")
    pinned = instance.strategy_version
    versions = (
        await session.scalars(
            select(StrategyVersion).where(
                StrategyVersion.strategy_id == pinned.strategy_id,
                StrategyVersion.status == "published",
            )
        )
    ).all()
    candidate = latest_compatible(versions, current=pinned.version, engine_version="1.0.0")
    if candidate is None:
        raise CompareVersionError("no compatible update")

    suffix = uuid4().hex[:8]
    base = await _base_request(session, user, instance, payload, key=f"cmp-{suffix}-base")
    current_payload = base.model_copy(update={"idempotency_key": f"cmp-{suffix}-current"})
    candidate_payload = base.model_copy(update={"idempotency_key": f"cmp-{suffix}-candidate"})
    # shortcut: the two submissions are not one transaction; a failed second run leaves the first.
    current = await submit_backtest(
        session,
        user,
        current_payload,
        settings=settings,
        queue=queue,
        now=now,
        version_id=pinned.id,
    )
    candidate_outcome = await submit_backtest(
        session,
        user,
        candidate_payload,
        settings=settings,
        queue=queue,
        now=now,
        version_id=candidate.id,
    )
    return CompareOutcome(current, candidate_outcome)
