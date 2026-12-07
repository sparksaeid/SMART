"""Persist Risk Guard decisions and pause/resume an instance safely."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from smart_risk import RiskDecision, RiskReason, risk_message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.audit import write_audit
from smart_api.models.risk import RiskDecisionRecord
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.notifications.service import create_notification
from smart_api.notifications.types import NotificationType
from smart_api.repositories.base import TenantContext

Language = Literal["fa", "en"]

PAUSE_REASONS = frozenset(
    {
        RiskReason.DAILY_LOSS,
        RiskReason.WEEKLY_LOSS,
        RiskReason.DRAWDOWN,
        RiskReason.CONSECUTIVE_LOSSES,
        RiskReason.MARGIN_LEVEL,
    }
)


class RiskResumeError(RuntimeError):
    """The instance is not risk-paused."""


async def record_decision(
    session: AsyncSession,
    user: User,
    instance: StrategyInstance,
    decision: RiskDecision,
    *,
    context: dict[str, Any] | None = None,
    now: datetime | None = None,
) -> RiskDecisionRecord:
    moment = now or datetime.now(UTC)
    values = context or {}
    record = RiskDecisionRecord(
        user_id=user.id,
        instance_id=instance.id,
        action=decision.action.value,
        reason=decision.reason.value,
        quantity=decision.quantity,
        risk_pct=decision.risk_pct,
        risk_amount=decision.risk_amount,
        payload={"values": values},
    )
    session.add(record)
    if decision.reason in PAUSE_REASONS and instance.paper_status == "running":
        instance.paper_status = "paused"
        instance.risk_paused_at = moment
        instance.risk_pause_reason = decision.reason.value
        await create_notification(
            session,
            TenantContext(user.id),
            notification_type=NotificationType.RISK_GUARD_TRIGGERED,
            payload={
                "instance_id": str(instance.id),
                "name": instance.name,
                "reason": decision.reason.value,
            },
            timezone_name=user.timezone,
            now=moment,
        )
        await write_audit(
            session,
            actor_id=user.id,
            action="risk.pause",
            entity="strategy_instance",
            entity_id=str(instance.id),
            diff={"reason": decision.reason.value},
        )
    await session.commit()
    await session.refresh(record)
    return record


async def resume(
    session: AsyncSession,
    user: User,
    instance_id: UUID,
) -> StrategyInstance:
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
    if instance.risk_paused_at is None:
        raise RiskResumeError("instance is not risk-paused")
    instance.risk_paused_at = None
    instance.risk_pause_reason = None
    if instance.paper_status == "paused":
        instance.paper_status = "running"
        instance.paper_run_since = datetime.now(UTC)
    await write_audit(
        session,
        actor_id=user.id,
        action="risk.resume",
        entity="strategy_instance",
        entity_id=str(instance.id),
        diff={},
    )
    await session.commit()
    await session.refresh(instance)
    return instance


async def list_decisions(
    session: AsyncSession,
    user: User,
    instance_id: UUID,
    *,
    language: Language,
    limit: int = 50,
) -> list[tuple[RiskDecisionRecord, str]]:
    rows = (
        await session.scalars(
            select(RiskDecisionRecord)
            .where(
                RiskDecisionRecord.instance_id == instance_id,
                RiskDecisionRecord.user_id == user.id,
            )
            .order_by(RiskDecisionRecord.created_at.desc())
            .limit(limit)
        )
    ).all()
    return [
        (
            record,
            risk_message(
                RiskReason(record.reason),
                language,
                **dict((record.payload or {}).get("values") or {}),
            ),
        )
        for record in rows
    ]
