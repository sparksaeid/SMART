"""Compare two finished backtests."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CompareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    run_ids: list[UUID] = Field(min_length=2, max_length=2)

    @field_validator("run_ids")
    @classmethod
    def _distinct(cls, values: list[UUID]) -> list[UUID]:
        if len(set(values)) != 2:
            raise ValueError("run_ids must be distinct")
        return values


class MetricDelta(BaseModel):
    model_config = ConfigDict(frozen=True)

    first: str | None
    second: str | None
    delta: str | None


class CompareRun(BaseModel):
    model_config = ConfigDict(frozen=True)

    run_id: UUID
    symbol: str
    timeframe: str


class BacktestCompareResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    runs: list[CompareRun]
    deltas: dict[str, MetricDelta]
