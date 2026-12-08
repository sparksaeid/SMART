"""Admin instance operations and global stop contracts."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AdminInstanceItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    name: str
    user_id: UUID
    telegram_id: int
    username: str | None
    strategy_key: str
    version: str
    mode: str
    status: str
    paper_status: str
    symbols: list[str]
    timeframe: str
    risk_pause_reason: str | None
    created_at: datetime


class AdminInstanceListResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    items: list[AdminInstanceItem]
    total: int
    limit: int
    offset: int


class ForceStateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    reason: str | None = Field(default=None, max_length=200)


class ForceStateResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    instance_id: UUID
    status: str
    paper_status: str
    risk_pause_reason: str | None
    changed: bool


class GlobalStopRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    confirmation: str


class GlobalStopResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    stopped: int


class MaintenanceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    enabled: bool
    message_en: str | None = Field(default=None, max_length=500)
    message_fa: str | None = Field(default=None, max_length=500)


class MaintenanceResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    enabled: bool
    message_en: str
    message_fa: str
    updated_at: datetime | None
