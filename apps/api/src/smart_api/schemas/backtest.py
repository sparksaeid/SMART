"""Strict backtest request and frozen snapshot contracts."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from smart_marketdata.types import Timeframe

_SYMBOL = re.compile(r"^[A-Z0-9._-]{3,20}$")


class BacktestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    instance_id: UUID
    symbols: list[str] = Field(min_length=1, max_length=10)
    timeframe: Timeframe
    start: datetime
    end: datetime
    initial_balance: Decimal = Field(
        default=Decimal("10000"),
        gt=0,
        le=Decimal("10000000"),
    )
    leverage: int = Field(default=100, ge=1, le=500)
    risk_percent: Decimal = Field(default=Decimal("1"), gt=0, le=10)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=64)

    @field_validator("symbols")
    @classmethod
    def _normalize_symbols(cls, values: list[str]) -> list[str]:
        seen: set[str] = set()
        normalized: list[str] = []
        for value in values:
            symbol = value.strip().upper()
            if not _SYMBOL.fullmatch(symbol):
                raise ValueError(f"invalid symbol: {value}")
            if symbol not in seen:
                seen.add(symbol)
                normalized.append(symbol)
        if not normalized:
            raise ValueError("at least one symbol is required")
        return normalized

    @field_validator("start", "end")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("timestamps must be timezone-aware")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def _range(self) -> BacktestRequest:
        if self.end <= self.start:
            raise ValueError("end must be after start")
        return self


class StrategySnapshot(BaseModel):
    model_config = ConfigDict(frozen=True)

    instance_id: UUID
    name: str
    strategy_key: str
    version: str
    params: dict[str, Any]
    symbols: list[str]
    timeframe: Timeframe


class BacktestSnapshot(BaseModel):
    model_config = ConfigDict(frozen=True)

    strategy: StrategySnapshot
    symbols: list[str]
    timeframe: Timeframe
    start: datetime
    end: datetime
    initial_balance: Decimal
    leverage: int
    risk_percent: Decimal
    created_at: datetime
    content_hash: str
