"""Result and trade API contracts for finished backtests."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class EquityPointOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    time: datetime
    equity: Decimal


class EquitySeries(BaseModel):
    model_config = ConfigDict(frozen=True)

    points: list[EquityPointOut]
    total_points: int
    stride: int
    downsampled: bool


class BacktestResultResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    run_id: UUID
    status: str
    schema_version: int
    summary: dict[str, Any]
    data_version: str | None
    equity: EquitySeries
    trades_total: int
    finished_at: datetime | None


class TradeOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    side: str
    entry_time: datetime
    exit_time: datetime
    pnl: Decimal
    r_multiple: Decimal | None
    symbol: str
    entry_price: Decimal | None
    exit_price: Decimal | None


class BacktestTradesResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    items: list[TradeOut]
    total: int
    next_cursor: int | None
