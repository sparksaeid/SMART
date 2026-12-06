"""Market data provider port and typed errors."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from datetime import datetime
from typing import Protocol

from smart_marketdata.types import Candle, Quote, SymbolSpec, Timeframe


class MarketDataError(RuntimeError):
    """Base error for provider failures."""


class UnknownSymbol(MarketDataError):
    def __init__(self, symbol: str) -> None:
        super().__init__(f"unknown symbol: {symbol}")
        self.symbol = symbol


class InvalidRange(MarketDataError):
    """The requested time range is invalid."""


class MarketDataProvider(Protocol):
    async def get_candles(
        self,
        symbol: str,
        timeframe: Timeframe,
        start: datetime,
        end: datetime,
    ) -> list[Candle]: ...

    async def get_symbol_spec(self, symbol: str) -> SymbolSpec: ...

    def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]: ...
