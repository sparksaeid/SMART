"""Market data provider ports and adapters."""

from smart_marketdata.fixture import FixtureProvider
from smart_marketdata.provider import (
    InvalidRange,
    MarketDataError,
    MarketDataProvider,
    UnknownSymbol,
)
from smart_marketdata.types import Candle, Quote, SymbolSpec, Timeframe

__all__ = [
    "Candle",
    "FixtureProvider",
    "InvalidRange",
    "MarketDataError",
    "MarketDataProvider",
    "Quote",
    "SymbolSpec",
    "Timeframe",
    "UnknownSymbol",
]

__version__ = "1.0.0"
