"""Candle series contracts for the price chart."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class CandleOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    time: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal


class BacktestCandlesResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    run_id: UUID
    symbol: str
    timeframe: str
    candles: list[CandleOut]
    total_points: int
    stride: int
    downsampled: bool
