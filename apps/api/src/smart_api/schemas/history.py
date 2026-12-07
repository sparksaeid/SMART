"""History request and response models."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class DealResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    deal_id: str
    position_id: str
    symbol: str
    side: str
    volume: Decimal
    price: Decimal
    profit: Decimal
    commission: Decimal
    swap: Decimal
    entry: str
    source: str
    result: str
    closed_at: datetime


class HistoryPage(BaseModel):
    model_config = ConfigDict(frozen=True)

    items: list[DealResponse]
    next_cursor: str | None = None
