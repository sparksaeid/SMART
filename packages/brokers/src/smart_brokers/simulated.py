"""Deterministic in-memory broker gateway for tests, paper mode and UI fixtures."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal

from smart_marketdata.types import Quote, SymbolSpec

from smart_brokers.errors import (
    BrokerError,
    Disconnected,
    InvalidRequest,
    PositionNotFound,
    UnknownSymbol,
)
from smart_brokers.types import (
    AccessLevel,
    BrokerAccountInfo,
    BrokerDeal,
    BrokerPosition,
    BrokerSide,
    DealEntry,
    DealSource,
    OrderReceipt,
    OrderRequest,
)

_TICKET_START = 1000


def _key(symbol: str) -> str:
    return symbol.strip().upper()


class SimulatedGateway:
    """Monitor-only gateway; deliberately has no trade methods."""

    def __init__(
        self,
        *,
        account: BrokerAccountInfo,
        positions: Sequence[BrokerPosition] = (),
        deals: Sequence[BrokerDeal] = (),
        specs: Mapping[str, SymbolSpec] | None = None,
        quotes: Mapping[str, Quote] | None = None,
        connect_error: BrokerError | None = None,
    ) -> None:
        self._account = account
        self._positions = list(positions)
        self._deals = list(deals)
        self._specs = {_key(symbol): spec for symbol, spec in (specs or {}).items()}
        self._quotes = {_key(symbol): quote for symbol, quote in (quotes or {}).items()}
        self._connect_error = connect_error
        self._connected = False
        self._next_ticket = _TICKET_START

    @property
    def access_level(self) -> AccessLevel:
        return AccessLevel.MONITOR

    @property
    def connected(self) -> bool:
        return self._connected

    async def connect(self) -> None:
        if self._connect_error is not None:
            raise self._connect_error
        self._connected = True

    async def disconnect(self) -> None:
        self._connected = False

    def _ensure_connected(self) -> None:
        if not self._connected:
            raise Disconnected("gateway is not connected")

    def _spec(self, symbol: str) -> SymbolSpec:
        spec = self._specs.get(_key(symbol))
        if spec is None:
            raise UnknownSymbol(symbol)
        return spec

    def _quote(self, symbol: str) -> Quote:
        quote = self._quotes.get(_key(symbol))
        if quote is None:
            raise UnknownSymbol(symbol)
        return quote

    async def get_account(self) -> BrokerAccountInfo:
        self._ensure_connected()
        return self._account

    async def get_positions(self) -> list[BrokerPosition]:
        self._ensure_connected()
        return list(self._positions)

    async def get_history(self, start: datetime, end: datetime) -> list[BrokerDeal]:
        self._ensure_connected()
        if start.tzinfo is None or end.tzinfo is None:
            raise InvalidRequest("history bounds must be timezone-aware")
        start_utc = start.astimezone(UTC)
        end_utc = end.astimezone(UTC)
        if end_utc < start_utc:
            raise InvalidRequest("history end is before start")
        return [
            deal
            for deal in sorted(self._deals, key=lambda item: item.closed_at)
            if start_utc <= deal.closed_at < end_utc
        ]

    async def get_symbol_spec(self, symbol: str) -> SymbolSpec:
        self._ensure_connected()
        return self._spec(symbol)

    async def get_quote(self, symbol: str) -> Quote:
        self._ensure_connected()
        return self._quote(symbol)


class SimulatedTradeGateway(SimulatedGateway):
    """Trade-capable simulated gateway used by paper mode and trade tests."""

    @property
    def access_level(self) -> AccessLevel:
        return AccessLevel.TRADE

    def _position(self, position_id: str) -> BrokerPosition:
        for position in self._positions:
            if position.position_id == position_id:
                return position
        raise PositionNotFound(position_id)

    def _check_volume(self, volume: Decimal, spec: SymbolSpec) -> None:
        if volume < spec.min_lot or volume > spec.max_lot:
            raise InvalidRequest(f"volume must be between {spec.min_lot} and {spec.max_lot}")
        if volume % spec.lot_step != 0:
            raise InvalidRequest(f"volume must be a multiple of {spec.lot_step}")

    async def place_order(self, request: OrderRequest) -> OrderReceipt:
        self._ensure_connected()
        spec = self._spec(request.symbol)
        quote = self._quote(request.symbol)
        self._check_volume(request.volume, spec)
        price = quote.ask if request.side is BrokerSide.BUY else quote.bid
        ticket = self._next_ticket
        self._next_ticket += 1
        position_id = f"pos-{ticket}"
        self._positions.append(
            BrokerPosition(
                position_id=position_id,
                symbol=request.symbol,
                side=request.side,
                volume=request.volume,
                open_price=price,
                current_price=price,
                floating_pnl=Decimal("0"),
                opened_at=quote.time,
                stop_loss=request.stop_loss,
                take_profit=request.take_profit,
            )
        )
        self._deals.append(
            BrokerDeal(
                deal_id=f"deal-{ticket}",
                position_id=position_id,
                symbol=request.symbol,
                side=request.side,
                entry=DealEntry.IN,
                volume=request.volume,
                price=price,
                profit=Decimal("0"),
                closed_at=quote.time,
                source=DealSource.SMART,
            )
        )
        return OrderReceipt(
            order_id=f"order-{ticket}",
            position_id=position_id,
            price=price,
            volume=request.volume,
            retcode=10009,
        )

    async def modify_position(
        self,
        position_id: str,
        *,
        stop_loss: Decimal | None = None,
        take_profit: Decimal | None = None,
    ) -> None:
        self._ensure_connected()
        if stop_loss is None and take_profit is None:
            raise InvalidRequest("stop_loss or take_profit is required")
        position = self._position(position_id)
        updated = replace(
            position,
            stop_loss=position.stop_loss if stop_loss is None else stop_loss,
            take_profit=position.take_profit if take_profit is None else take_profit,
        )
        self._positions[self._positions.index(position)] = updated

    async def close_position(
        self,
        position_id: str,
        *,
        volume: Decimal | None = None,
    ) -> OrderReceipt:
        self._ensure_connected()
        position = self._position(position_id)
        if volume is not None and volume != position.volume:
            raise InvalidRequest("partial close is not supported")
        spec = self._spec(position.symbol)
        quote = self._quote(position.symbol)
        price = quote.bid if position.side is BrokerSide.BUY else quote.ask
        direction = Decimal("1") if position.side is BrokerSide.BUY else Decimal("-1")
        profit = (price - position.open_price) * position.volume * spec.contract_size * direction
        ticket = self._next_ticket
        self._next_ticket += 1
        self._positions.remove(position)
        self._deals.append(
            BrokerDeal(
                deal_id=f"deal-{ticket}",
                position_id=position.position_id,
                symbol=position.symbol,
                side=position.side,
                entry=DealEntry.OUT,
                volume=position.volume,
                price=price,
                profit=profit,
                closed_at=quote.time,
                source=DealSource.SMART,
            )
        )
        return OrderReceipt(
            order_id=f"order-{ticket}",
            position_id=position.position_id,
            price=price,
            volume=position.volume,
            retcode=10009,
        )
