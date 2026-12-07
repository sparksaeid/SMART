"""Economic calendar responses and sync health."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class NewsEventResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    event_id: str
    time_utc: datetime
    currency: str
    impact: str
    title: str
    forecast: str | None
    previous: str | None
    actual: str | None
    revision: int
    affects: bool


class NewsListResponse(BaseModel):
    items: list[NewsEventResponse]


class NewsHealthResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: str
    event_count: int
    last_attempt_at: datetime | None
    last_success_at: datetime | None
    last_error: str | None
