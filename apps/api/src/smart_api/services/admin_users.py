"""Admin user search, redacted support view, suspension and limit overrides."""

from __future__ import annotations

from typing import Any, cast
from uuid import UUID

from fastapi import Request
from smart_core.config import Settings
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.audit import write_audit
from smart_api.models.backtest import BacktestRun
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.models.user_limit import UserLimit
from smart_api.schemas.admin_users import (
    AdminBacktestSummary,
    AdminInstanceSummary,
    AdminLimits,
    AdminUserDetail,
    AdminUserSummary,
    LimitsUpdate,
    Overflow,
)
from smart_api.services.backtest_limits import LimitPolicy, policy_from_settings


class AdminUserError(RuntimeError):
    """The admin action is not allowed for this user."""


async def list_users(
    session: AsyncSession,
    query: str,
    *,
    limit: int,
    offset: int,
) -> tuple[list[AdminUserSummary], int]:
    term = query.strip()
    filters = []
    if term:
        if term.isdigit():
            filters.append(
                or_(
                    User.telegram_id == int(term),
                    User.username.ilike(f"%{term}%"),
                )
            )
        else:
            filters.append(User.username.ilike(f"%{term}%"))
    total = int(await session.scalar(select(func.count()).select_from(User).where(*filters)) or 0)
    rows = (
        await session.scalars(
            select(User)
            .where(*filters)
            .order_by(User.created_at.desc(), User.id)
            .offset(offset)
            .limit(limit)
        )
    ).all()
    return [_summary(user) for user in rows], total


async def user_detail(
    session: AsyncSession,
    user_id: UUID,
    settings: Settings,
) -> AdminUserDetail:
    user = await session.get(User, user_id)
    if user is None:
        raise LookupError("user not found")
    instance_rows = (
        await session.execute(
            select(StrategyInstance, StrategyVersion, Strategy)
            .join(
                StrategyVersion,
                StrategyVersion.id == StrategyInstance.strategy_version_id,
            )
            .join(Strategy, Strategy.id == StrategyVersion.strategy_id)
            .where(StrategyInstance.user_id == user.id)
            .order_by(StrategyInstance.created_at.desc())
        )
    ).all()
    backtest_count = int(
        await session.scalar(
            select(func.count()).select_from(BacktestRun).where(BacktestRun.user_id == user.id)
        )
        or 0
    )
    recent = (
        await session.scalars(
            select(BacktestRun)
            .where(BacktestRun.user_id == user.id)
            .order_by(BacktestRun.created_at.desc())
            .limit(5)
        )
    ).all()
    limits = await effective_limits(session, user, settings)
    return AdminUserDetail(
        **_summary(user).model_dump(),
        timezone=user.timezone,
        risk_ack_at=user.risk_ack_at,
        deleted_at=user.deleted_at,
        limits=limits,
        instances=[
            AdminInstanceSummary(
                id=instance.id,
                name=instance.name,
                strategy_key=strategy.key,
                version=version.version,
                status=instance.status,
                mode=instance.mode,
                paper_status=instance.paper_status,
                symbols=list(instance.symbols),
                timeframe=instance.timeframe,
                created_at=instance.created_at,
            )
            for instance, version, strategy in instance_rows
        ],
        backtest_count=backtest_count,
        recent_backtests=[
            AdminBacktestSummary(
                id=run.id,
                status=run.status,
                created_at=run.created_at,
                finished_at=run.finished_at,
            )
            for run in recent
        ],
    )


async def set_suspension(
    session: AsyncSession,
    *,
    admin_id: UUID,
    user_id: UUID,
    suspended: bool,
    reason: str | None,
    request: Request | None = None,
) -> tuple[User, bool]:
    user = await session.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None:
        raise LookupError("user not found")
    if user.role == "admin":
        raise AdminUserError("admin accounts cannot be suspended")
    if user.status == "deleted" or user.deleted_at is not None:
        raise AdminUserError("user is deleted")
    target = "suspended" if suspended else "active"
    if user.status == target:
        return user, False
    before = user.status
    user.status = target
    await write_audit(
        session,
        actor_id=admin_id,
        action="admin.user_suspended" if suspended else "admin.user_unsuspended",
        entity="user",
        entity_id=str(user.id),
        diff={
            "status": {"from": before, "to": target},
            "reason": reason,
        },
        request=request,
    )
    await session.commit()
    await session.refresh(user)
    return user, True


async def update_limits(
    session: AsyncSession,
    *,
    admin_id: UUID,
    user_id: UUID,
    payload: LimitsUpdate,
    settings: Settings,
    request: Request | None = None,
) -> AdminLimits:
    user = await session.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None:
        raise LookupError("user not found")
    if user.status == "deleted" or user.deleted_at is not None:
        raise AdminUserError("user is deleted")
    stored = await session.scalar(select(UserLimit).where(UserLimit.user_id == user.id))
    base = (
        LimitPolicy(
            max_concurrent=stored.max_concurrent,
            max_years=stored.max_years,
            daily_quota=stored.daily_quota,
            overflow=cast(Overflow, stored.overflow),
        )
        if stored is not None
        else policy_from_settings(settings)
    )
    before = _policy_dict(base)
    values: dict[str, Any] = {
        "max_concurrent": payload.max_concurrent or base.max_concurrent,
        "max_years": payload.max_years or base.max_years,
        "daily_quota": (
            payload.daily_quota if payload.daily_quota is not None else base.daily_quota
        ),
        "overflow": payload.overflow or base.overflow,
    }
    if stored is None:
        stored = UserLimit(user_id=user.id, **values)
        session.add(stored)
    else:
        stored.max_concurrent = values["max_concurrent"]
        stored.max_years = values["max_years"]
        stored.daily_quota = values["daily_quota"]
        stored.overflow = values["overflow"]
    await write_audit(
        session,
        actor_id=admin_id,
        action="admin.user_limits_updated",
        entity="user",
        entity_id=str(user.id),
        diff={"from": before, "to": values},
        request=request,
    )
    await session.commit()
    return AdminLimits(
        max_concurrent=values["max_concurrent"],
        max_years=values["max_years"],
        daily_quota=values["daily_quota"],
        overflow=values["overflow"],
        is_override=True,
    )


async def effective_limits(
    session: AsyncSession,
    user: User,
    settings: Settings,
) -> AdminLimits:
    stored = await session.scalar(select(UserLimit).where(UserLimit.user_id == user.id))
    if stored is None:
        policy = policy_from_settings(settings)
        return AdminLimits(
            max_concurrent=policy.max_concurrent,
            max_years=policy.max_years,
            daily_quota=policy.daily_quota,
            overflow=policy.overflow,
            is_override=False,
        )
    return AdminLimits(
        max_concurrent=stored.max_concurrent,
        max_years=stored.max_years,
        daily_quota=stored.daily_quota,
        overflow=cast(Overflow, stored.overflow),
        is_override=True,
    )


def _summary(user: User) -> AdminUserSummary:
    return AdminUserSummary(
        id=user.id,
        telegram_id=user.telegram_id,
        username=user.username,
        language=user.language,
        status=user.status,
        role=user.role,
        plan=user.plan,
        created_at=user.created_at,
    )


def _policy_dict(policy: LimitPolicy) -> dict[str, Any]:
    return {
        "max_concurrent": policy.max_concurrent,
        "max_years": policy.max_years,
        "daily_quota": policy.daily_quota,
        "overflow": policy.overflow,
    }
