"""Admin broadcast preview and queued delivery."""

from __future__ import annotations

from uuid import UUID

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.audit import write_audit
from smart_api.models.user import User
from smart_api.notifications.service import create_notification
from smart_api.notifications.types import NotificationType
from smart_api.repositories.base import TenantContext
from smart_api.schemas.admin_flags import (
    BroadcastPreviewResponse,
    BroadcastRecipient,
    BroadcastRequest,
    BroadcastResult,
)


async def _recipients(session: AsyncSession, payload: BroadcastRequest) -> list[User]:
    statement = select(User).where(
        User.status == "active",
        User.deleted_at.is_(None),
    )
    if payload.target == "ids":
        statement = statement.where(User.id.in_(payload.user_ids or []))
    return list((await session.scalars(statement.order_by(User.created_at))).all())


async def preview(
    session: AsyncSession,
    payload: BroadcastRequest,
) -> BroadcastPreviewResponse:
    users = await _recipients(session, payload)
    return BroadcastPreviewResponse(
        targeted=len(users),
        sample=[
            BroadcastRecipient(
                user_id=user.id,
                telegram_id=user.telegram_id,
                username=user.username,
                language=user.language,
            )
            for user in users[:5]
        ],
        title_en=payload.title_en,
        title_fa=payload.title_fa,
        body_en=payload.body_en,
        body_fa=payload.body_fa,
    )


async def send(
    session: AsyncSession,
    *,
    admin_id: UUID,
    payload: BroadcastRequest,
    request: Request | None = None,
) -> BroadcastResult:
    users = await _recipients(session, payload)
    queued = deferred = suppressed = 0
    notification_payload: dict[str, object] = {
        "title_en": payload.title_en,
        "title_fa": payload.title_fa,
        "body_en": payload.body_en,
        "body_fa": payload.body_fa,
    }
    for user in users:
        delivery = await create_notification(
            session,
            TenantContext(user.id),
            notification_type=NotificationType.ADMIN_BROADCAST,
            payload=notification_payload,
            timezone_name=user.timezone,
        )
        if delivery.notification is not None:
            if delivery.decision.action == "defer":
                deferred += 1
            else:
                queued += 1
        else:
            suppressed += 1
    outcome = BroadcastResult(
        targeted=len(users),
        queued=queued,
        deferred=deferred,
        suppressed=suppressed,
    )
    await write_audit(
        session,
        actor_id=admin_id,
        action="admin.broadcast_sent",
        entity="platform",
        entity_id="broadcast",
        diff={
            "targeted": outcome.targeted,
            "queued": outcome.queued,
            "deferred": outcome.deferred,
            "suppressed": outcome.suppressed,
            "title_en": payload.title_en,
            "title_fa": payload.title_fa,
        },
        request=request,
    )
    await session.commit()
    return outcome
