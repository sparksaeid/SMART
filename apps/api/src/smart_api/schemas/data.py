"""Coverage response models."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CoverageResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    symbol: str
    timeframe: str
    start: datetime
    end: datetime
    covered: bool
    data_version: str | None
    available_start: datetime | None
    available_end: datetime | None
    quality_flags: list[str]
