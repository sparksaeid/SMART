"""Admin instance listing, forced state changes and global emergency stop."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from fastapi import Request
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.audit import write_audit
from smart_api.models.paper import PaperEvent
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.notifications.service import create_notification
from smart_api.notifications.types import NotificationType
from smart_api.repositories.base import TenantContext
from smart_api.schemas.admin_instances import AdminInstanceItem
from smart_api.services.paper import accumulate_runtime

Action = Literal["pause", "stop"]
CONFIRMATION = "STOP ALL"


class GlobalStopError(RuntimeError):
    """The admin instance action cannot be applied."""


async def list_instances(
    session: AsyncSession,
    *,
    query: str,
    status: str | None,
    mode: str | None,
    paper_status: str | None,
    limit: int,
    offset: int,
) -> tuple[list[AdminInstanceItem], int]:
    filters: list[Any] = []
    term = query.strip()
    if term:
        conditions: list[Any] = [
            StrategyInstance.name.ilike(f"%{term}%"),
            User.username.ilike(f"%{term}%"),
            Strategy.key.ilike(f"%{term}%"),
        ]
        if term.isdigit():
            conditions.append(User.telegram_id == int(term))
        filters.append(or_(*conditions))
    if status:
        filters.append(StrategyInstance.status == status)
    if mode:
        filters.append(StrategyInstance.mode == mode)
    if paper_status:
        filters.append(StrategyInstance.paper_status == paper_status)
    base = (
        select(StrategyInstance)
        .join(User, User.id == StrategyInstance.user_id)
        .join(StrategyVersion, StrategyVersion.id == StrategyInstance.strategy_version_id)
        .join(Strategy, Strategy.id == StrategyVersion.strategy_id)
        .where(*filters)
    )
    total = int(await session.scalar(select(func.count()).select_from(base.subquery())) or 0)
    rows = (
        await session.execute(
            select(StrategyInstance, User, StrategyVersion, Strategy)
            .join(User, User.id == StrategyInstance.user_id)
            .join(
                StrategyVersion,
                StrategyVersion.id == StrategyInstance.strategy_version_id,
            )
            .join(Strategy, Strategy.id == StrategyVersion.strategy_id)
            .where(*filters)
            .order_by(StrategyInstance.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
    ).all()
    return [
        AdminInstanceItem(
            id=instance.id,
            name=instance.name,
            user_id=user.id,
            telegram_id=user.telegram_id,
            username=user.username,
            strategy_key=strategy.key,
            version=version.version,
            mode=instance.mode,
            status=instance.status,
            paper_status=instance.paper_status,
            symbols=list(instance.symbols),
            timeframe=instance.timeframe,
            risk_pause_reason=instance.risk_pause_reason,
            created_at=instance.created_at,
        )
        for instance, user, version, strategy in rows
    ], total


async def force_instance_state(
    session: AsyncSession,
    *,
    admin_id: UUID,
    instance_id: UUID,
    action: Action,
    reason: str | None,
    now: datetime | None = None,
    request: Request | None = None,
) -> tuple[StrategyInstance, bool]:
    moment = now or datetime.now(UTC)
    instance = await session.scalar(
        select(StrategyInstance).where(StrategyInstance.id == instance_id).with_for_update()
    )
    if instance is None:
        raise LookupError("instance not found")
    user = await session.get(User, instance.user_id)
    if user is None:
        raise LookupError("user not found")
    before = {
        "status": instance.status,
        "paper_status": instance.paper_status,
        "risk_pause_reason": instance.risk_pause_reason,
    }
    if instance.mode == "paper":
        target = "paused" if action == "pause" else "stopped"
        if instance.paper_status == target:
            return instance, False
        if action == "pause" and instance.paper_status != "running":
            raise GlobalStopError("paper instance is not running")
        if action == "stop" and instance.paper_status == "stopped":
            return instance, False
        accumulate_runtime(instance, moment)
        instance.paper_status = target
        session.add(
            PaperEvent(
                user_id=instance.user_id,
                instance_id=instance.id,
                type="paused" if action == "pause" else "stopped",
                payload={
                    "by": "admin",
                    "reason": reason,
                    "at": moment.isoformat(),
                },
            )
        )
        notification_type = (
            NotificationType.INSTANCE_PAUSED
            if action == "pause"
            else NotificationType.INSTANCE_STOPPED
        )
    else:
        if action == "pause":
            if instance.risk_pause_reason == "admin_paused":
                return instance, False
            instance.risk_paused_at = moment
            instance.risk_pause_reason = "admin_paused"
            notification_type = NotificationType.INSTANCE_PAUSED
        else:
            if instance.status == "archived":
                return instance, False
            instance.status = "archived"
            instance.risk_paused_at = moment
            instance.risk_pause_reason = "admin_stopped"
            notification_type = NotificationType.INSTANCE_STOPPED
    await create_notification(
        session,
        TenantContext(instance.user_id),
        notification_type=notification_type,
        payload={"instance_id": str(instance.id), "name": instance.name},
        timezone_name=user.timezone,
        now=moment,
    )
    after = {
        "status": instance.status,
        "paper_status": instance.paper_status,
        "risk_pause_reason": instance.risk_pause_reason,
    }
    await write_audit(
        session,
        actor_id=admin_id,
        action=f"admin.instance_{'paused' if action == 'pause' else 'stopped'}",
        entity="strategy_instance",
        entity_id=str(instance.id),
        diff={"from": before, "to": after, "reason": reason},
        request=request,
    )
    await session.commit()
    await session.refresh(instance)
    return instance, True


async def global_emergency_stop(
    session: AsyncSession,
    *,
    admin_id: UUID,
    confirmation: str,
    now: datetime | None = None,
    request: Request | None = None,
) -> int:
    if confirmation.strip().upper() != CONFIRMATION:
        raise GlobalStopError("type STOP ALL to confirm")
    moment = now or datetime.now(UTC)
    instances = (
        await session.scalars(
            select(StrategyInstance)
            .where(
                StrategyInstance.mode == "live",
                StrategyInstance.status == "active",
            )
            .with_for_update()
        )
    ).all()
    users = {
        user.id: user
        for user in (
            await session.scalars(
                select(User).where(User.id.in_([instance.user_id for instance in instances]))
            )
        ).all()
    }
    for instance in instances:
        instance.risk_paused_at = moment
        instance.risk_pause_reason = "global_emergency_stop"
        user = users.get(instance.user_id)
        await create_notification(
            session,
            TenantContext(instance.user_id),
            notification_type=NotificationType.PLATFORM_EMERGENCY_STOP,
            payload={"instance_id": str(instance.id), "name": instance.name},
            timezone_name=user.timezone if user else "UTC",
            now=moment,
        )
        await write_audit(
            session,
            actor_id=admin_id,
            action="admin.instance_emergency_paused",
            entity="strategy_instance",
            entity_id=str(instance.id),
            diff={"reason": "global_emergency_stop", "at": moment.isoformat()},
            request=request,
        )
    await write_audit(
        session,
        actor_id=admin_id,
        action="admin.global_emergency_stop",
        entity="platform",
        entity_id="global",
        diff={"stopped": len(instances), "at": moment.isoformat()},
        request=request,
    )
    await session.commit()
    return len(instances)
