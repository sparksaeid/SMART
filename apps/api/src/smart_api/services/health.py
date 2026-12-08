"""Aggregate platform metrics and component health for the admin dashboard."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

from redis.asyncio import Redis
from smart_core.config import Settings
from smart_core.health import ARQ_QUEUE_KEY, WORKER_HEALTH_KEY, WORKER_HEALTH_TTL_SECONDS
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.models.account import BrokerAccount
from smart_api.models.backtest import BacktestRun
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.schemas.admin_health import (
    HealthComponent,
    PlatformHealthResponse,
    PlatformMetrics,
    TerminalCounts,
)
from smart_api.services.data_health import health_items


async def platform_health(
    session: AsyncSession,
    settings: Settings,
    redis: Redis,
    *,
    now: datetime | None = None,
) -> PlatformHealthResponse:
    moment = now or datetime.now(UTC)
    active_users = await _count(
        session,
        select(func.count())
        .select_from(User)
        .where(User.status == "active", User.deleted_at.is_(None)),
    )
    active_instances = await _count(
        session,
        select(func.count())
        .select_from(StrategyInstance)
        .where(StrategyInstance.status == "active"),
    )
    paper_running = await _count(
        session,
        select(func.count())
        .select_from(StrategyInstance)
        .where(StrategyInstance.paper_status == "running"),
    )
    running_backtests = await _count(
        session,
        select(func.count())
        .select_from(BacktestRun)
        .where(BacktestRun.status.in_(("queued", "running"))),
    )
    failure_rate = await _failure_rate(session, moment)
    terminals = await _terminals(session)

    redis_component, queue_depth, redis_ok = await _redis_component(redis, moment)
    worker_component = (
        await _worker_component(redis, moment)
        if redis_ok
        else HealthComponent(
            name="worker",
            status="down",
            detail="redis unavailable",
            checked_at=moment,
        )
    )
    feed_component = _feed_component(settings, moment)
    terminal_component = _terminal_component(terminals, moment)

    components = [
        HealthComponent(name="database", status="ok", detail=None, checked_at=moment),
        redis_component,
        worker_component,
        feed_component,
        terminal_component,
    ]
    return PlatformHealthResponse(
        generated_at=moment,
        metrics=PlatformMetrics(
            active_users=active_users,
            active_instances=active_instances,
            paper_running=paper_running,
            running_backtests=running_backtests,
            queue_depth=queue_depth,
            backtest_failure_rate=failure_rate,
            terminals=terminals,
        ),
        components=components,
    )


async def _count(session: AsyncSession, statement: Select[int]) -> int:
    return int(await session.scalar(statement) or 0)


async def _failure_rate(session: AsyncSession, moment: datetime) -> float | None:
    since = moment - timedelta(hours=24)
    finished = await _count(
        session,
        select(func.count())
        .select_from(BacktestRun)
        .where(
            BacktestRun.created_at >= since,
            BacktestRun.status.in_(("done", "failed", "canceled")),
        ),
    )
    failed = await _count(
        session,
        select(func.count())
        .select_from(BacktestRun)
        .where(BacktestRun.created_at >= since, BacktestRun.status == "failed"),
    )
    if finished == 0:
        return None
    return round(failed / finished, 4)


async def _terminals(session: AsyncSession) -> TerminalCounts:
    rows = (
        await session.execute(
            select(BrokerAccount.status, func.count()).group_by(BrokerAccount.status)
        )
    ).all()
    counts = {str(status): int(count) for status, count in rows}
    return TerminalCounts(
        total=sum(counts.values()),
        connected=counts.get("connected", 0),
        error=counts.get("error", 0),
    )


async def _redis_component(
    redis: Redis,
    moment: datetime,
) -> tuple[HealthComponent, int | None, bool]:
    try:
        await redis.ping()
        depth = int(await redis.zcard(ARQ_QUEUE_KEY))
    except Exception:
        return (
            HealthComponent(
                name="redis",
                status="down",
                detail="ping failed",
                checked_at=moment,
            ),
            None,
            False,
        )
    return (
        HealthComponent(
            name="redis",
            status="ok",
            detail=f"queue depth {depth}",
            checked_at=moment,
        ),
        depth,
        True,
    )


async def _worker_component(redis: Redis, moment: datetime) -> HealthComponent:
    try:
        raw = await redis.get(WORKER_HEALTH_KEY)
    except Exception:
        raw = None
    if raw is None:
        return HealthComponent(
            name="worker",
            status="down",
            detail="no heartbeat",
            checked_at=moment,
        )
    try:
        payload = json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw)
        heartbeat = datetime.fromisoformat(str(payload["at"]))
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        return HealthComponent(
            name="worker",
            status="down",
            detail="invalid heartbeat",
            checked_at=moment,
        )
    age = (moment - heartbeat).total_seconds()
    if age > WORKER_HEALTH_TTL_SECONDS:
        return HealthComponent(
            name="worker",
            status="down",
            detail=f"stale heartbeat ({int(age)}s)",
            checked_at=moment,
        )
    return HealthComponent(
        name="worker",
        status="ok",
        detail=f"heartbeat {max(int(age), 0)}s ago",
        checked_at=moment,
    )


def _feed_component(settings: Settings, moment: datetime) -> HealthComponent:
    items = health_items(settings)
    failed = [item for item in items if item.status == "failed"]
    if not items:
        return HealthComponent(
            name="market_data",
            status="unknown",
            detail="no synced feeds",
            checked_at=moment,
        )
    if failed:
        return HealthComponent(
            name="market_data",
            status="degraded",
            detail=f"{len(failed)} of {len(items)} feeds failed",
            checked_at=moment,
        )
    return HealthComponent(
        name="market_data",
        status="ok",
        detail=f"{len(items)} feeds healthy",
        checked_at=moment,
    )


def _terminal_component(counts: TerminalCounts, moment: datetime) -> HealthComponent:
    if counts.error > 0:
        return HealthComponent(
            name="terminals",
            status="degraded",
            detail=f"{counts.error} of {counts.total} accounts in error",
            checked_at=moment,
        )
    return HealthComponent(
        name="terminals",
        status="ok",
        detail=f"{counts.connected} of {counts.total} accounts connected",
        checked_at=moment,
    )
