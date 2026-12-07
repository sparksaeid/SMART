"""WebSocket snapshot for a paper strategy instance."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class InstancePositionOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    symbol: str
    side: str
    volume: Decimal
    open_price: Decimal
    open_time: datetime


class InstanceDecisionOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    type: str
    message: str
    created_at: datetime


class InstanceUpdate(BaseModel):
    model_config = ConfigDict(frozen=True)

    type: Literal["instance"] = "instance"
    id: UUID
    mode: str
    status: str
    paper_status: str
    virtual_balance: Decimal
    balance: Decimal
    equity: Decimal
    positions: list[InstancePositionOut]
    decisions: list[InstanceDecisionOut]
    as_of: datetime
