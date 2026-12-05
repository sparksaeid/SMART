"""Settings, about and account-data API contracts."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from smart_api.schemas.notifications import NotificationPreferencesResponse


class SettingsResponse(BaseModel):
    language: Literal["fa", "en"]
    timezone: str
    theme: Literal["auto", "dark", "light"]
    haptics_enabled: bool
    number_format: Literal["locale", "latin"]
    notifications: NotificationPreferencesResponse


class SettingsUpdate(BaseModel):
    language: Literal["fa", "en"] | None = None
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    theme: Literal["auto", "dark", "light"] | None = None
    haptics_enabled: bool | None = None
    number_format: Literal["locale", "latin"] | None = None


class AboutResponse(BaseModel):
    version: str
    docs_url: str
    support_url: str
    legal: str
