"""Admin log and audit search contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class LogEntryItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    timestamp: str | None
    level: str | None
    event: str | None
    request_id: str | None
    user_id: str | None
    data: dict[str, Any]


class LogListResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    items: list[LogEntryItem]
    total: int
    limit: int
    offset: int


class AuditEntryItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    actor_id: UUID | None
    action: str
    entity: str
    entity_id: str | None
    diff: dict[str, Any]
    request_id: str | None
    ip: str | None
    created_at: datetime


class AuditListResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    items: list[AuditEntryItem]
    total: int
    limit: int
    offset: int
