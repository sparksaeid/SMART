"""Admin news health, manual sync and CSV import contracts."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AdminNewsHealthResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: str
    provider: str
    event_count: int
    last_attempt_at: datetime | None
    last_success_at: datetime | None
    last_error: str | None
    stale_after_minutes: int


class NewsSyncResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: str
    inserted: int
    updated: int
    unchanged: int
    event_count: int
    last_success_at: datetime | None
    error: str | None


class NewsImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    csv: str = Field(min_length=1, max_length=1_000_000)


class NewsImportResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    inserted: int
    updated: int
    unchanged: int
    rows: int
