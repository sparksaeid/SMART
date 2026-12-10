"""Market-data adapter over a connected MT5 monitor gateway."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Sequence
from datetime import datetime

from smart_marketdata.types import Candle, Quote, SymbolSpec, Timeframe

from smart_brokers.errors import BrokerError
from smart_brokers.mt5.gateway import Mt5MonitorGateway


class Mt5MarketDataProvider:
    """Candles and polled quotes from the platform MT5 data terminal."""

    def __init__(self, gateway: Mt5MonitorGateway, *, poll_seconds: float = 2.0) -> None:
        if poll_seconds <= 0:
            raise ValueError("poll_seconds must be positive")
        self._gateway = gateway
        self._poll_seconds = poll_seconds
        self._connected = False

    async def connect(self) -> None:
        if not self._connected:
            await self._gateway.connect()
            self._connected = True

    async def disconnect(self) -> None:
        if not self._connected:
            return
        await self._gateway.disconnect()
        self._connected = False

    async def get_candles(
        self,
        symbol: str,
        timeframe: Timeframe,
        start: datetime,
        end: datetime,
    ) -> list[Candle]:
        try:
            await self.connect()
            return await self._gateway.get_candles(symbol, timeframe, start, end)
        except BrokerError:
            self._connected = False
            raise

    async def get_symbol_spec(self, symbol: str) -> SymbolSpec:
        try:
            await self.connect()
            return await self._gateway.get_symbol_spec(symbol)
        except BrokerError:
            self._connected = False
            raise

    def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]:
        async def stream() -> AsyncIterator[Quote]:
            await self.connect()
            while True:
                try:
                    for symbol in symbols:
                        yield await self._gateway.get_quote(symbol)
                except BrokerError:
                    self._connected = False
                    raise
                await asyncio.sleep(self._poll_seconds)

        return stream()
