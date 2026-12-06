"""Backtest submission, idempotency and cancellation."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.audit import write_audit
from smart_api.models.backtest import BacktestIdempotency, BacktestRun
from smart_api.models.user import User
from smart_api.schemas.backtest import BacktestSnapshot


async def create_run(
    session: AsyncSession,
    user: User,
    snapshot: BacktestSnapshot,
    *,
    cache_key: str,
    idempotency_key: str | None = None,
    data_version: str | None = None,
) -> tuple[BacktestRun, bool]:
    if idempotency_key:
        existing = await _find_idempotent(session, user.id, idempotency_key)
        if existing is not None:
            return existing, False

    run = BacktestRun(
        user_id=user.id,
        strategy_instance_id=snapshot.strategy.instance_id,
        request_snapshot=snapshot.model_dump(mode="json"),
        cache_key=cache_key,
        data_version=data_version,
        status="queued",
    )
    session.add(run)
    await session.flush()
    if idempotency_key:
        session.add(
            BacktestIdempotency(
                user_id=user.id,
                idempotency_key=idempotency_key,
                run_id=run.id,
            )
        )
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        if idempotency_key:
            existing = await _find_idempotent(session, user.id, idempotency_key)
            if existing is not None:
                return existing, False
        raise
    await session.refresh(run)
    return run, True


async def cancel_run(
    session: AsyncSession,
    redis: Any,
    user: User,
    run_id: UUID,
    *,
    request: Request | None = None,
) -> bool:
    run = await session.scalar(
        select(BacktestRun).where(
            BacktestRun.id == run_id,
            BacktestRun.user_id == user.id,
        )
    )
    if run is None or run.status not in {"queued", "running"}:
        return False
    await redis.set(f"backtest:cancel:{run_id}", "1", ex=3600)
    await write_audit(
        session,
        actor_id=user.id,
        action="backtest.cancel_requested",
        entity="backtest_run",
        entity_id=str(run_id),
        diff={"status": run.status},
        request=request,
    )
    await session.commit()
    return True


async def retry_run(
    session: AsyncSession,
    user: User,
    run_id: UUID,
) -> bool:
    run = await session.scalar(
        select(BacktestRun).where(
            BacktestRun.id == run_id,
            BacktestRun.user_id == user.id,
        )
    )
    if run is None or run.status != "failed":
        return False
    run.status = "queued"
    run.progress = 0
    run.error = None
    run.finished_at = None
    await session.commit()
    return True


async def _find_idempotent(
    session: AsyncSession,
    user_id: UUID,
    key: str,
) -> BacktestRun | None:
    record = await session.scalar(
        select(BacktestIdempotency).where(
            BacktestIdempotency.user_id == user_id,
            BacktestIdempotency.idempotency_key == key,
        )
    )
    if record is None:
        return None
    return await session.get(BacktestRun, record.run_id)
