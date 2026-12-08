"""Tenant-scoped paper instance controls with audit and localized events."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from fastapi import Request
from smart_core.errors import AppError, ErrorCode
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.audit import write_audit
from smart_api.models.paper import PaperEvent
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.models.version_deprecation import VersionDeprecation
from smart_api.notifications.service import create_notification
from smart_api.notifications.types import NotificationType
from smart_api.repositories.base import TenantContext

Action = Literal["start", "pause", "stop"]
Language = Literal["fa", "en"]

_EVENTS = {
    "started": {"en": "Paper run started", "fa": "اجرای آزمایشی آغاز شد"},
    "paused": {"en": "Paper run paused", "fa": "اجرای آزمایشی موقتاً متوقف شد"},
    "stopped": {"en": "Paper run stopped", "fa": "اجرای آزمایشی پایان یافت"},
    "decision": {"en": "Strategy decision", "fa": "تصمیم استراتژی"},
    "position_opened": {"en": "Position opened", "fa": "پوزیشن باز شد"},
    "position_closed": {"en": "Position closed", "fa": "پوزیشن بسته شد"},
    "error": {"en": "Paper run error", "fa": "خطای اجرای آزمایشی"},
}
_TARGET = {"start": "running", "pause": "paused", "stop": "stopped"}


async def transition(
    session: AsyncSession,
    user: User,
    instance_id: UUID,
    action: Action,
    request: Request | None = None,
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
        raise AppError(ErrorCode.NOT_FOUND, "Instance not found", status_code=404)
    if instance.mode != "paper":
        raise AppError(ErrorCode.CONFLICT, "Instance is not in paper mode", status_code=409)
    target = _TARGET[action]
    current = instance.paper_status
    if current == target:
        return instance
    if action == "start":
        if current not in {"stopped", "paused"}:
            raise AppError(ErrorCode.CONFLICT, "Paper instance cannot start", status_code=409)
        if instance.virtual_balance <= 0:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Virtual balance must be positive",
                status_code=422,
            )
        force_stopped = await session.scalar(
            select(VersionDeprecation.id).where(
                VersionDeprecation.version_id == instance.strategy_version_id,
                VersionDeprecation.force_stopped_at.is_not(None),
            )
        )
        if force_stopped is not None:
            raise AppError(
                ErrorCode.CONFLICT,
                "This strategy version was force-stopped; upgrade the instance before resuming",
                status_code=409,
            )
    elif action == "pause" and current != "running":
        raise AppError(ErrorCode.CONFLICT, "Paper instance is not running", status_code=409)
    elif action == "stop" and current not in {"running", "paused"}:
        raise AppError(ErrorCode.CONFLICT, "Paper instance is already stopped", status_code=409)

    now = datetime.now(UTC)
    paused = current == "paused"
    if action in {"pause", "stop"}:
        _accumulate_runtime(instance, now)
    instance.paper_status = target
    if action == "start":
        instance.status = "active"
        instance.paper_started_at = instance.paper_started_at or now
        if instance.paper_run_since is None:
            instance.paper_run_since = now
    payload: dict[str, Any] = {
        "from": current,
        "to": target,
        "at": now.isoformat(),
    }
    if action == "start":
        payload["resumed"] = paused
    if action == "stop":
        # shortcut: the runtime flattens the simulated book; the API only records the request.
        payload["open_positions"] = len((instance.paper_state or {}).get("positions") or [])
    session.add(
        PaperEvent(
            user_id=user.id,
            instance_id=instance.id,
            type={"start": "started", "pause": "paused", "stop": "stopped"}[action],
            payload=payload,
        )
    )
    await write_audit(
        session,
        actor_id=user.id,
        action=f"paper.{action}",
        entity="strategy_instance",
        entity_id=str(instance.id),
        diff={"from": current, "to": target},
        request=request,
    )
    if action in {"pause", "stop"}:
        await create_notification(
            session,
            TenantContext(user.id),
            notification_type=(
                NotificationType.INSTANCE_PAUSED
                if action == "pause"
                else NotificationType.INSTANCE_STOPPED
            ),
            payload={"instance_id": str(instance.id), "name": instance.name},
            timezone_name=user.timezone,
            now=now,
        )
    await session.commit()
    await session.refresh(instance)
    return instance


async def list_events(
    session: AsyncSession,
    user: User,
    instance_id: UUID,
    *,
    language: Language,
    limit: int = 50,
) -> list[tuple[PaperEvent, str]]:
    exists = await session.scalar(
        select(StrategyInstance.id).where(
            StrategyInstance.id == instance_id,
            StrategyInstance.user_id == user.id,
        )
    )
    if exists is None:
        raise AppError(ErrorCode.NOT_FOUND, "Instance not found", status_code=404)
    rows = (
        await session.scalars(
            select(PaperEvent)
            .where(
                PaperEvent.instance_id == instance_id,
                PaperEvent.user_id == user.id,
            )
            .order_by(PaperEvent.created_at.desc())
            .limit(limit)
        )
    ).all()
    return [(event, event_message(event, language)) for event in rows]


def event_message(event: PaperEvent, language: Language) -> str:
    copy = _EVENTS.get(event.type, _EVENTS["decision"])
    message = copy[language]
    symbol = (event.payload or {}).get("symbol")
    if symbol and event.type in {"position_opened", "position_closed"}:
        return f"{message} {symbol}"
    return message


def _accumulate_runtime(instance: StrategyInstance, now: datetime) -> None:
    since = instance.paper_run_since
    if since is None:
        return
    if since.tzinfo is None:
        since = since.replace(tzinfo=UTC)
    seconds = (now - since).total_seconds()
    if seconds > 0:
        instance.paper_run_seconds = (instance.paper_run_seconds or 0) + Decimal(str(seconds))
    instance.paper_run_since = None
