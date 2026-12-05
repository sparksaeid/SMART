"""Notification and preference API contracts."""

from __future__ import annotations

from datetime import datetime, time
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from smart_api.notifications.types import NotificationType


class NotificationItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    type: str
    payload: dict[str, Any]
    created_at: datetime
    deliver_after: datetime | None
    read_at: datetime | None


class NotificationListResponse(BaseModel):
    items: list[NotificationItem]
    unread_count: int


class NotificationPreferencesResponse(BaseModel):
    types: dict[str, bool]
    quiet_hours_enabled: bool
    quiet_hours_start: str | None
    quiet_hours_end: str | None


class NotificationPreferencesUpdate(BaseModel):
    types: dict[NotificationType, bool] | None = None
    quiet_hours_enabled: bool | None = None
    quiet_hours_start: time | None = None
    quiet_hours_end: time | None = None
