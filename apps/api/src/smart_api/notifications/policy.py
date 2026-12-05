"""Pure delivery policy: per-type suppression and quiet-hour deferral."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from smart_api.notifications.types import ALL_TYPES, CRITICAL_TYPES, NotificationType


@dataclass(frozen=True, slots=True)
class NotificationPreferences:
    types: dict[str, bool]
    quiet_hours_enabled: bool
    quiet_hours_start: time | None
    quiet_hours_end: time | None


@dataclass(frozen=True, slots=True)
class DeliveryDecision:
    action: Literal["deliver", "defer", "suppress"]
    deliver_after: datetime | None = None


def default_preferences() -> NotificationPreferences:
    return NotificationPreferences(
        types={notification_type.value: True for notification_type in ALL_TYPES},
        quiet_hours_enabled=False,
        quiet_hours_start=None,
        quiet_hours_end=None,
    )


def effective_types(preferences: NotificationPreferences) -> dict[str, bool]:
    return {
        notification_type.value: preferences.types.get(notification_type.value, True)
        for notification_type in ALL_TYPES
    }


def _zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def _inside_quiet_hours(current: time, start: time, end: time) -> bool:
    if start == end:
        return False
    if start < end:
        return start <= current < end
    return current >= start or current < end


def _next_quiet_end(local_now: datetime, start: time, end: time, zone: ZoneInfo) -> datetime:
    candidate = datetime.combine(local_now.date(), end, tzinfo=zone)
    if start > end and local_now.time() >= start:
        candidate += timedelta(days=1)
    return candidate


def decide_delivery(
    notification_type: NotificationType,
    preferences: NotificationPreferences,
    now: datetime,
    timezone_name: str,
) -> DeliveryDecision:
    if not effective_types(preferences)[notification_type.value]:
        return DeliveryDecision("suppress")

    if notification_type in CRITICAL_TYPES:
        return DeliveryDecision("deliver")

    if (
        not preferences.quiet_hours_enabled
        or preferences.quiet_hours_start is None
        or preferences.quiet_hours_end is None
    ):
        return DeliveryDecision("deliver")

    zone = _zone(timezone_name)
    aware_now = now if now.tzinfo is not None else now.replace(tzinfo=UTC)
    local_now = aware_now.astimezone(zone)
    if not _inside_quiet_hours(
        local_now.time(),
        preferences.quiet_hours_start,
        preferences.quiet_hours_end,
    ):
        return DeliveryDecision("deliver")

    deliver_after = _next_quiet_end(
        local_now,
        preferences.quiet_hours_start,
        preferences.quiet_hours_end,
        zone,
    )
    return DeliveryDecision("defer", deliver_after.astimezone(UTC))
