"""Market-data adapter over a connected MT5 monitor gateway."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Sequence
from datetime import datetime

from smart_marketdata.types import Candle, Quote, SymbolSpec, Timeframe

from smart_brokers.mt5.gateway import Mt5MonitorGateway


class Mt5MarketDataProvider:
    """Candles and polled quotes from the platform MT5 data terminal."""

    def __init__(self, gateway: Mt5MonitorGateway, *, poll_seconds: float = 2.0) -> None:
        if poll_seconds <= 0:
            raise ValueError("poll_seconds must be positive")
        self._gateway = gateway
        self._poll_seconds = poll_seconds

    async def connect(self) -> None:
        await self._gateway.connect()

    async def disconnect(self) -> None:
        await self._gateway.disconnect()

    async def get_candles(
        self,
        symbol: str,
        timeframe: Timeframe,
        start: datetime,
        end: datetime,
    ) -> list[Candle]:
        return await self._gateway.get_candles(symbol, timeframe, start, end)

    async def get_symbol_spec(self, symbol: str) -> SymbolSpec:
        return await self._gateway.get_symbol_spec(symbol)

    def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]:
        async def stream() -> AsyncIterator[Quote]:
            while True:
                for symbol in symbols:
                    yield await self._gateway.get_quote(symbol)
                await asyncio.sleep(self._poll_seconds)

        return stream()
