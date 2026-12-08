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


class AdminVersionItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    version: str
    status: str
    published_at: datetime | None
    changelog_en: str
    changelog_fa: str
    adoption: int
    deprecated_at: datetime | None
    force_stopped_at: datetime | None


class AdminStrategyItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    key: str
    name: str
    description: str
    status: str
    versions: list[AdminVersionItem]


class AdminStrategyListResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    items: list[AdminStrategyItem]


class ChangelogUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    changelog_en: str = Field(min_length=1, max_length=4000)
    changelog_fa: str = Field(min_length=1, max_length=4000)


class ChangelogResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    version_id: UUID
    changelog_en: str
    changelog_fa: str


class PublishResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    version_id: UUID
    version: str
    status: str
    changed: bool
