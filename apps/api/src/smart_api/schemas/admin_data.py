"""Admin data import and health response models."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field
from smart_marketdata.types import Timeframe


class CsvImportRequest(BaseModel):
    symbol: str = Field(pattern=r"^[A-Za-z0-9._-]{3,20}$")
    timeframe: Timeframe
    csv: str = Field(min_length=1)


class CsvImportResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    symbol: str
    timeframe: str
    rows: int
    start: datetime
    end: datetime
    imported_at: datetime
    provenance: str


class DataHealthItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    broker: str
    symbol: str
    timeframe: str
    status: str
    last_sync: datetime | None
    rows: int
    coverage_start: datetime | None
    coverage_end: datetime | None
    quality_flags: list[str]
    error: str | None
    data_version: str | None


class DataHealthResponse(BaseModel):
    items: list[DataHealthItem]
