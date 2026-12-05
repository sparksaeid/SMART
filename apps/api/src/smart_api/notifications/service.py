"""Persist notifications only when their delivery policy allows it."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.models.notification import Notification
from smart_api.models.user_settings import UserSettings
from smart_api.notifications.policy import (
    DeliveryDecision,
    NotificationPreferences,
    decide_delivery,
)
from smart_api.notifications.types import NotificationType
from smart_api.repositories.base import TenantContext
from smart_api.repositories.notifications import NotificationRepository
from smart_api.repositories.settings import UserSettingsRepository


@dataclass(frozen=True, slots=True)
class DeliveryResult:
    notification: Notification | None
    decision: DeliveryDecision


def preferences_from_settings(settings: UserSettings) -> NotificationPreferences:
    return NotificationPreferences(
        types=dict(settings.notification_types or {}),
        quiet_hours_enabled=settings.quiet_hours_enabled,
        quiet_hours_start=settings.quiet_hours_start,
        quiet_hours_end=settings.quiet_hours_end,
    )


async def create_notification(
    session: AsyncSession,
    tenant: TenantContext,
    *,
    notification_type: NotificationType,
    payload: dict[str, object] | None = None,
    timezone_name: str = "UTC",
    now: datetime | None = None,
) -> DeliveryResult:
    settings = await UserSettingsRepository(session, tenant).get_or_create()
    decision = decide_delivery(
        notification_type,
        preferences_from_settings(settings),
        now or datetime.now(UTC),
        timezone_name,
    )
    if decision.action == "suppress":
        return DeliveryResult(None, decision)

    notification = await NotificationRepository(session, tenant).create(
        notification_type=notification_type.value,
        payload=payload or {},
        deliver_after=decision.deliver_after,
    )
    return DeliveryResult(notification, decision)
