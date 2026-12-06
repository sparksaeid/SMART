"""Deterministic in-memory market data provider for tests and development."""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping, Sequence
from datetime import UTC, datetime

from smart_marketdata.provider import InvalidRange, UnknownSymbol
from smart_marketdata.types import Candle, Quote, SymbolSpec, Timeframe

CandleKey = tuple[str, Timeframe]


class FixtureProvider:
    def __init__(
        self,
        *,
        candles: Mapping[CandleKey, Sequence[Candle]] | None = None,
        specs: Mapping[str, SymbolSpec] | None = None,
        quotes: Mapping[str, Quote] | None = None,
    ) -> None:
        self._candles = {
            (symbol.strip().upper(), timeframe): tuple(items)
            for (symbol, timeframe), items in (candles or {}).items()
        }
        self._specs = {symbol.strip().upper(): value for symbol, value in (specs or {}).items()}
        self._quotes = {symbol.strip().upper(): value for symbol, value in (quotes or {}).items()}
        for (symbol, timeframe), items in self._candles.items():
            if any(item.symbol != symbol or item.timeframe is not timeframe for item in items):
                raise ValueError(f"candle key does not match {symbol} {timeframe}")
            if list(items) != sorted(items, key=lambda item: item.open_time):
                raise ValueError(f"candles for {symbol} {timeframe} are not ordered")

    async def get_candles(
        self,
        symbol: str,
        timeframe: Timeframe,
        start: datetime,
        end: datetime,
    ) -> list[Candle]:
        key = (symbol.strip().upper(), timeframe)
        if key not in self._candles and key[0] not in self._specs:
            raise UnknownSymbol(key[0])
        if start.tzinfo is None or end.tzinfo is None:
            raise InvalidRange("range bounds must be timezone-aware")
        start_utc = start.astimezone(UTC)
        end_utc = end.astimezone(UTC)
        if end_utc < start_utc:
            raise InvalidRange("range end is before start")
        return [
            candle
            for candle in self._candles.get(key, ())
            if candle.open_time >= start_utc and candle.close_time <= end_utc
        ]

    async def get_symbol_spec(self, symbol: str) -> SymbolSpec:
        spec = self._specs.get(symbol.strip().upper())
        if spec is None:
            raise UnknownSymbol(symbol)
        return spec

    def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]:
        async def stream() -> AsyncIterator[Quote]:
            for value in symbols:
                symbol = value.strip().upper()
                quote = self._quotes.get(symbol)
                if quote is None:
                    raise UnknownSymbol(symbol)
                yield quote

        return stream()
