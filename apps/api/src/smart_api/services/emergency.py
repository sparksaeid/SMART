"""Deliberate emergency stop for a paper instance."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.audit import write_audit
from smart_api.models.paper import PaperEvent
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.notifications.service import create_notification
from smart_api.notifications.types import NotificationType
from smart_api.repositories.base import TenantContext

Mode = Literal["pause", "flatten"]


class EmergencyStopError(RuntimeError):
    """The instance cannot be emergency-stopped."""


async def emergency_stop(
    session: AsyncSession,
    user: User,
    instance_id: UUID,
    *,
    mode: Mode,
    hold_ms: int,
    confirmed: bool,
) -> StrategyInstance:
    if not confirmed or hold_ms < 1200:
        raise EmergencyStopError("emergency stop requires a deliberate hold")
    instance = await session.scalar(
        select(StrategyInstance)
        .where(
            StrategyInstance.id == instance_id,
            StrategyInstance.user_id == user.id,
        )
        .with_for_update()
    )
    if instance is None:
        raise LookupError("instance not found")
    if instance.mode != "paper":
        raise EmergencyStopError("emergency stop is only wired for paper in v1")
    if instance.paper_status == "stopped":
        return instance

    now = datetime.now(UTC)
    state = dict(instance.paper_state or {})
    state["emergency_stop"] = {
        "mode": mode,
        "at": now.isoformat(),
        "flatten_requested": mode == "flatten",
    }
    instance.paper_state = state
    instance.paper_status = "paused"
    instance.risk_paused_at = now
    instance.risk_pause_reason = "emergency_stop"
    session.add(
        PaperEvent(
            user_id=user.id,
            instance_id=instance.id,
            type="paused",
            payload={"emergency": True, "mode": mode, "at": now.isoformat()},
        )
    )
    await create_notification(
        session,
        TenantContext(user.id),
        notification_type=NotificationType.INSTANCE_STOPPED,
        payload={
            "instance_id": str(instance.id),
            "name": instance.name,
            "emergency": True,
            "mode": mode,
        },
        timezone_name=user.timezone,
        now=now,
    )
    await write_audit(
        session,
        actor_id=user.id,
        action="instance.emergency_stop",
        entity="strategy_instance",
        entity_id=str(instance.id),
        diff={"mode": mode, "hold_ms": hold_ms},
    )
    await session.commit()
    await session.refresh(instance)
    return instance
