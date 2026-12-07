"""Account statistics response models."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class DailyPnlResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    day: date
    profit: Decimal
    trades: int


class AccountStatsResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    pnl_today: Decimal
    pnl_week: Decimal
    pnl_month: Decimal
    total_trades: int
    wins: int
    losses: int
    breakeven: int
    win_rate: Decimal
    profit_factor: Decimal | None
    avg_r: Decimal | None
    max_drawdown: Decimal
    best_trade: Decimal | None
    worst_trade: Decimal | None
    calendar: list[DailyPnlResponse]
    as_of: datetime
