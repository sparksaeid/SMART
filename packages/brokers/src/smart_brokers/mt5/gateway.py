"""Read-only MetaTrader5 gateway over an injected bridge client."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any, TypeVar

from smart_marketdata.symbols import SymbolError, SymbolRegistry
from smart_marketdata.types import Candle, Quote, SymbolSpec, Timeframe

from smart_brokers.errors import (
    BrokerError,
    BrokerTimeout,
    Disconnected,
    InvalidRequest,
    UnknownSymbol,
)
from smart_brokers.mt5.client import Mt5Client, Mt5Credentials, init_error
from smart_brokers.mt5.health import CircuitBreaker, HealthSnapshot
from smart_brokers.mt5.mapping import (
    SMART_MAGIC,
    map_account,
    map_candle,
    map_deal,
    map_position,
    map_quote,
    map_symbol_spec,
)
from smart_brokers.types import (
    AccessLevel,
    BrokerAccountInfo,
    BrokerDeal,
    BrokerPosition,
)

T = TypeVar("T")

_MT5_TIMEFRAMES = {
    Timeframe.M1: 1,
    Timeframe.M5: 5,
    Timeframe.M15: 15,
    Timeframe.M30: 30,
    Timeframe.H1: 16385,
    Timeframe.H4: 16388,
    Timeframe.D1: 16408,
    Timeframe.W1: 32769,
}


class Mt5MonitorGateway:
    """Monitor-only gateway; there is deliberately no trade surface."""

    def __init__(
        self,
        client: Mt5Client,
        credentials: Mt5Credentials,
        *,
        symbols: SymbolRegistry,
        broker_id: str = "aron",
        timeout: float = 30.0,
        leverage: int = 100,
        smart_magic: int = SMART_MAGIC,
        clock: Callable[[], datetime] | None = None,
        breaker: CircuitBreaker | None = None,
        server_utc_offset: timedelta = timedelta(0),
    ) -> None:
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        if leverage <= 0:
            raise ValueError("leverage must be positive")
        self._client = client
        self._credentials = credentials
        self._symbols = symbols
        self._broker_id = broker_id
        self._timeout = timeout
        self._leverage = leverage
        self._smart_magic = smart_magic
        self._server_utc_offset = server_utc_offset
        self._clock = clock or (lambda: datetime.now(UTC))
        self._breaker = breaker or CircuitBreaker()
        self._connected = False

    @property
    def access_level(self) -> AccessLevel:
        return AccessLevel.MONITOR

    @property
    def health(self) -> HealthSnapshot:
        return self._breaker.snapshot

    async def _call(self, function: Callable[..., T], *args: Any, **kwargs: Any) -> T:
        self._breaker.ensure_closed()
        try:
            result = await asyncio.wait_for(
                asyncio.to_thread(function, *args, **kwargs), timeout=self._timeout
            )
        except TimeoutError as exc:
            # shortcut: a timed-out worker thread cannot be killed; the supervisor restarts it.
            self._breaker.record_failure()
            raise BrokerTimeout(f"MT5 call exceeded {self._timeout:g}s") from exc
        except BrokerError as exc:
            if isinstance(exc, (BrokerTimeout, Disconnected)):
                self._breaker.record_failure()
            raise
        self._breaker.record_success()
        return result

    def _ensure_connected(self) -> None:
        if not self._connected:
            raise Disconnected("MT5 gateway is not connected")

    def _unavailable(self) -> Disconnected:
        code, message = self._client.last_error()
        return Disconnected(f"MT5 unavailable ({code}): {message}")

    def _canonical(self, broker_symbol: str) -> str:
        try:
            return self._symbols.to_canonical(self._broker_id, broker_symbol)
        except SymbolError:
            return broker_symbol.strip().upper()

    def _broker_symbol(self, canonical: str) -> str:
        try:
            return self._symbols.to_broker(self._broker_id, canonical)
        except SymbolError as exc:
            raise UnknownSymbol(canonical) from exc

    async def connect(self) -> None:
        ok = await self._call(
            self._client.initialize,
            path=self._credentials.terminal_path,
            login=self._credentials.login,
            password=self._credentials.password,
            server=self._credentials.server,
            timeout=self._credentials.timeout_ms,
            portable=self._credentials.portable,
        )
        if not ok:
            code, message = self._client.last_error()
            raise init_error(code, message)
        self._connected = True

    async def disconnect(self) -> None:
        try:
            await self._call(self._client.shutdown)
        except BrokerError:
            pass
        finally:
            self._connected = False

    async def get_account(self) -> BrokerAccountInfo:
        self._ensure_connected()
        info = await self._call(self._client.account_info)
        if info is None:
            raise self._unavailable()
        return map_account(info, as_of=self._clock())

    async def get_positions(self) -> list[BrokerPosition]:
        self._ensure_connected()
        items = await self._call(self._client.positions_get)
        if items is None:
            raise self._unavailable()
        return [
            map_position(
                item,
                symbol=self._canonical(str(item.symbol)),
                server_utc_offset=self._server_utc_offset,
            )
            for item in items
        ]

    async def get_history(self, start: datetime, end: datetime) -> list[BrokerDeal]:
        self._ensure_connected()
        if start.tzinfo is None or end.tzinfo is None:
            raise InvalidRequest("history bounds must be timezone-aware")
        if end < start:
            raise InvalidRequest("history end is before start")
        server_start = start + self._server_utc_offset
        server_end = end + self._server_utc_offset
        items = await self._call(self._client.history_deals_get, server_start, server_end)
        if items is None:
            raise self._unavailable()
        return [
            map_deal(
                item,
                symbol=self._canonical(str(item.symbol)),
                smart_magic=self._smart_magic,
                server_utc_offset=self._server_utc_offset,
            )
            for item in items
        ]

    async def get_candles(
        self,
        symbol: str,
        timeframe: Timeframe,
        start: datetime,
        end: datetime,
    ) -> list[Candle]:
        self._ensure_connected()
        if start.tzinfo is None or end.tzinfo is None:
            raise InvalidRequest("candle bounds must be timezone-aware")
        if end < start:
            raise InvalidRequest("candle end is before start")
        canonical = symbol.strip().upper()
        broker_symbol = self._broker_symbol(canonical)
        await self._call(self._client.symbol_select, broker_symbol, True)
        server_start = start + self._server_utc_offset
        server_end = end + self._server_utc_offset
        items = await self._call(
            self._client.copy_rates_range,
            broker_symbol,
            _MT5_TIMEFRAMES[timeframe],
            server_start,
            server_end,
        )
        if items is None:
            raise self._unavailable()
        return [
            map_candle(
                item,
                symbol=canonical,
                timeframe=timeframe,
                server_utc_offset=self._server_utc_offset,
            )
            for item in items
        ]

    async def get_symbol_spec(self, symbol: str) -> SymbolSpec:
        self._ensure_connected()
        canonical = symbol.strip().upper()
        broker_symbol = self._broker_symbol(canonical)
        await self._call(self._client.symbol_select, broker_symbol, True)
        info = await self._call(self._client.symbol_info, broker_symbol)
        if info is None:
            raise UnknownSymbol(canonical)
        return map_symbol_spec(
            info,
            symbol=canonical,
            leverage=self._leverage,
        )

    async def get_quote(self, symbol: str) -> Quote:
        self._ensure_connected()
        canonical = symbol.strip().upper()
        tick = await self._call(self._client.symbol_info_tick, self._broker_symbol(canonical))
        if tick is None:
            raise UnknownSymbol(canonical)
        return map_quote(
            tick,
            symbol=canonical,
            server_utc_offset=self._server_utc_offset,
        )
