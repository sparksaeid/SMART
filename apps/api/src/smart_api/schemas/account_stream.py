"""WebSocket account/position update payloads."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict


class PositionUpdate(BaseModel):
    model_config = ConfigDict(frozen=True)

    position_id: str
    symbol: str
    side: str
    volume: Decimal
    open_price: Decimal
    current_price: Decimal
    stop_loss: Decimal | None = None
    take_profit: Decimal | None = None
    floating_pnl: Decimal
    opened_at: datetime


class AccountUpdate(BaseModel):
    model_config = ConfigDict(frozen=True)

    type: Literal["account"] = "account"
    balance: Decimal
    equity: Decimal
    margin_used: Decimal
    free_margin: Decimal
    floating_pnl: Decimal
    currency: str
    leverage: int
    trade_allowed: bool
    positions: list[PositionUpdate]
    as_of: datetime
