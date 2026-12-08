"""Admin strategy deprecation contracts."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DeprecateRequest(BaseModel):
    message_en: str = Field(min_length=1, max_length=1000)
    message_fa: str = Field(min_length=1, max_length=1000)


class DeprecationResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    version_id: UUID
    message_en: str
    message_fa: str
    deprecated_at: datetime
    force_stopped_at: datetime | None


class ForceStopResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    version_id: UUID
    stopped: int
