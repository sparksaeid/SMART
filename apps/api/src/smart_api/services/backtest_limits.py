"""Per-user backtest concurrency, period and daily quota limits."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal, cast
from uuid import UUID

from smart_core.config import Settings
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.models.backtest import BacktestRun
from smart_api.models.platform_flags import PlatformFlags
from smart_api.models.user import User
from smart_api.models.user_limit import UserLimit
from smart_api.schemas.admin_users import Overflow

Action = Literal["allow", "queue", "reject"]


@dataclass(frozen=True, slots=True)
class LimitPolicy:
    max_concurrent: int = 2
    max_years: int = 5
    daily_quota: int = 30
    overflow: Overflow = "reject"


@dataclass(frozen=True, slots=True)
class LimitDecision:
    action: Action
    reason: str | None = None

    @property
    def allowed(self) -> bool:
        return self.action != "reject"


def policy_from_settings(settings: Settings) -> LimitPolicy:
    return LimitPolicy(
        max_concurrent=settings.backtest_max_concurrent_per_user,
        max_years=settings.backtest_max_years,
        daily_quota=settings.backtest_daily_quota,
        overflow=settings.backtest_overflow_policy,
    )


def policy_for_user(
    user: User,
    settings: Settings,
    overrides: Mapping[UUID, LimitPolicy] | None = None,
) -> LimitPolicy:
    if overrides is not None and user.id in overrides:
        return overrides[user.id]
    return policy_from_settings(settings)


def evaluate_limits(
    *,
    active_runs: int,
    runs_today: int,
    start: datetime,
    end: datetime,
    now: datetime,
    policy: LimitPolicy,
) -> LimitDecision:
    if start.tzinfo is None or end.tzinfo is None or now.tzinfo is None:
        raise ValueError("timestamps must be timezone-aware")
    start_utc = start.astimezone(UTC)
    end_utc = end.astimezone(UTC)
    if end_utc <= start_utc:
        raise ValueError("end must be after start")

    if end_utc > _add_years(start_utc, policy.max_years):
        return LimitDecision("reject", "period_limit")
    if runs_today >= policy.daily_quota:
        return LimitDecision("reject", "daily_quota")
    if active_runs >= policy.max_concurrent:
        return LimitDecision(policy.overflow, "concurrency_limit")
    return LimitDecision("allow")


async def active_run_count(session: AsyncSession, user_id: UUID) -> int:
    statement = (
        select(func.count())
        .select_from(BacktestRun)
        .where(
            BacktestRun.user_id == user_id,
            BacktestRun.status.in_(("queued", "running")),
        )
    )
    return int(await session.scalar(statement) or 0)


async def runs_today_count(
    session: AsyncSession,
    user_id: UUID,
    now: datetime,
) -> int:
    day_start = now.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    statement = (
        select(func.count())
        .select_from(BacktestRun)
        .where(
            BacktestRun.user_id == user_id,
            BacktestRun.created_at >= day_start,
            BacktestRun.created_at < day_start + timedelta(days=1),
        )
    )
    return int(await session.scalar(statement) or 0)


async def check_limits(
    session: AsyncSession,
    user: User,
    settings: Settings,
    *,
    start: datetime,
    end: datetime,
    now: datetime,
    overrides: Mapping[UUID, LimitPolicy] | None = None,
) -> LimitDecision:
    if overrides is not None and user.id in overrides:
        policy = overrides[user.id]
    else:
        stored = await session.scalar(select(UserLimit).where(UserLimit.user_id == user.id))
        flags = await session.get(PlatformFlags, 1)
        policy = (
            LimitPolicy(
                max_concurrent=stored.max_concurrent,
                max_years=stored.max_years,
                daily_quota=stored.daily_quota,
                overflow=cast(Overflow, stored.overflow),
            )
            if stored is not None
            else LimitPolicy(
                max_concurrent=flags.backtest_max_concurrent,
                max_years=flags.backtest_max_years,
                daily_quota=flags.backtest_daily_quota,
                overflow="reject",
            )
            if flags is not None
            else policy_from_settings(settings)
        )
    return evaluate_limits(
        active_runs=await active_run_count(session, user.id),
        runs_today=await runs_today_count(session, user.id, now),
        start=start,
        end=end,
        now=now,
        policy=policy,
    )


def _add_years(value: datetime, years: int) -> datetime:
    try:
        return value.replace(year=value.year + years)
    except ValueError:
        return value.replace(year=value.year + years, day=28)
