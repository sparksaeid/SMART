"""Version update card and history responses."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator, model_validator


class ParamChangeResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    key: str
    kind: Literal["added", "removed", "changed"]
    old_key: str | None
    old: Any = None
    new: Any = None


class UpdateCardResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    available: bool
    breaking: bool
    current_version: str
    latest_version: str | None
    latest_version_id: UUID | None
    changelog_en: str
    changelog_fa: str
    changes: list[ParamChangeResponse]
    reason: str


class VersionHistoryItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    action: str
    from_version: str | None
    to_version: str
    from_params: dict[str, Any]
    to_params: dict[str, Any]
    created_at: datetime


class VersionHistoryResponse(BaseModel):
    items: list[VersionHistoryItem]


class CompareVersionsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    start: datetime | None = None
    end: datetime | None = None

    @field_validator("start", "end")
    @classmethod
    def _aware(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("timestamps must be timezone-aware")
        return value.astimezone(UTC) if value is not None else None

    @model_validator(mode="after")
    def _pair(self) -> CompareVersionsRequest:
        if (self.start is None) != (self.end is None):
            raise ValueError("start and end must be provided together")
        if self.start is not None and self.end is not None and self.end <= self.start:
            raise ValueError("end must be after start")
        return self


class CompareVersionsResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    current_run_id: UUID
    candidate_run_id: UUID
    current_cached: bool
    candidate_cached: bool
