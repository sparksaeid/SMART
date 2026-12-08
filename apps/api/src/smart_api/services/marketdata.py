"""Market data provider fallbacks for the API process."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence

from smart_marketdata.provider import MarketDataError
from smart_marketdata.types import Candle, Quote, SymbolSpec, Timeframe


class UnavailableMarketDataProvider:
    """Fails clearly until a production provider is wired."""

    async def get_candles(
        self,
        symbol: str,
        timeframe: Timeframe,
        start: object,
        end: object,
    ) -> list[Candle]:
        del symbol, timeframe, start, end
        raise MarketDataError("market data provider is not configured")

    async def get_symbol_spec(self, symbol: str) -> SymbolSpec:
        del symbol
        raise MarketDataError("market data provider is not configured")

    async def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]:
        del symbols
        raise MarketDataError("market data provider is not configured")
        yield  # type: ignore[unreachable]  # pragma: no cover
