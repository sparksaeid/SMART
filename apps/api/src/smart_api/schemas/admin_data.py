"""Admin data import and health response models."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field
from smart_marketdata.types import Timeframe


class CsvImportRequest(BaseModel):
    symbol: str = Field(pattern=r"^[A-Za-z0-9._-]{3,20}$")
    timeframe: Timeframe
    csv: str = Field(min_length=1, max_length=5_000_000)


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


class CoverageRangeItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    start: datetime
    end: datetime


class CoverageMapItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    broker: str
    symbol: str
    timeframe: str
    ranges: list[CoverageRangeItem]
    rows: int
    quality_flags: list[str]
    data_version: str
    last_sync: datetime | None


class CoverageMapResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    items: list[CoverageMapItem]
    generated_at: datetime


class QualityIssueItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    code: str
    start: datetime
    end: datetime
    count: int
    detail: str


class QualityReportResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    symbol: str
    timeframe: str
    start: datetime
    end: datetime
    rows: int
    ok: bool
    issues: list[QualityIssueItem]
    data_version: str | None


class ResyncRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    symbol: str = Field(pattern=r"^[A-Za-z0-9._-]{3,20}$")
    timeframe: Timeframe
    start: datetime
    end: datetime


class ResyncResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    symbol: str
    timeframe: str
    written: int
    total_rows: int
    data_version: str
    quality_flags: list[str]
