"""Shared notification preference presentation."""

from __future__ import annotations

from datetime import time

from smart_api.models.user_settings import UserSettings
from smart_api.notifications.policy import effective_types
from smart_api.notifications.service import preferences_from_settings
from smart_api.schemas.notifications import NotificationPreferencesResponse


def format_time(value: time | None) -> str | None:
    return value.strftime("%H:%M") if value is not None else None


def preferences_response(settings: UserSettings) -> NotificationPreferencesResponse:
    return NotificationPreferencesResponse(
        types=effective_types(preferences_from_settings(settings)),
        quiet_hours_enabled=settings.quiet_hours_enabled,
        quiet_hours_start=format_time(settings.quiet_hours_start),
        quiet_hours_end=format_time(settings.quiet_hours_end),
    )
