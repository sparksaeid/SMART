"""Broker gateway ports; monitor access has no trade surface by construction."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from decimal import Decimal
from typing import Protocol, runtime_checkable

from smart_marketdata.types import Quote, SymbolSpec

from smart_brokers.errors import ReadOnlyViolation
from smart_brokers.types import (
    AccessLevel,
    BrokerAccountInfo,
    BrokerDeal,
    BrokerPosition,
    OrderReceipt,
    OrderRequest,
)


@runtime_checkable
class MonitorGateway(Protocol):
    """Read-only broker surface used by accounts, positions and history."""

    @property
    def access_level(self) -> AccessLevel: ...

    async def connect(self) -> None: ...

    async def disconnect(self) -> None: ...

    async def get_account(self) -> BrokerAccountInfo: ...

    async def get_positions(self) -> list[BrokerPosition]: ...

    async def get_history(self, start: datetime, end: datetime) -> list[BrokerDeal]: ...

    async def get_symbol_spec(self, symbol: str) -> SymbolSpec: ...

    async def get_quote(self, symbol: str) -> Quote: ...


@runtime_checkable
class TradeGateway(MonitorGateway, Protocol):
    """Trade surface; only constructed for accounts with trade access."""

    async def place_order(self, request: OrderRequest) -> OrderReceipt: ...

    async def modify_position(
        self,
        position_id: str,
        *,
        stop_loss: Decimal | None = None,
        take_profit: Decimal | None = None,
    ) -> None: ...

    async def close_position(
        self,
        position_id: str,
        *,
        volume: Decimal | None = None,
    ) -> OrderReceipt: ...


def require_trade_access(
    gateway: MonitorGateway,
    *,
    audit: Callable[[str], None] | None = None,
) -> TradeGateway:
    """Return the trade surface or raise/audit a monitor-only violation."""
    if not isinstance(gateway, TradeGateway):
        if audit is not None:
            audit("read_only_violation")
        raise ReadOnlyViolation("monitor gateway has no trade methods")
    return gateway
