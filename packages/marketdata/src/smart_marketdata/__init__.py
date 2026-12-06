"""Market data provider ports and adapters."""

from smart_marketdata.fixture import FixtureProvider
from smart_marketdata.provider import (
    InvalidRange,
    MarketDataError,
    MarketDataProvider,
    UnknownSymbol,
)
from smart_marketdata.specs import PAPER_SPECS, paper_spec
from smart_marketdata.types import Candle, Quote, SymbolSpec, Timeframe

__all__ = [
    "PAPER_SPECS",
    "Candle",
    "FixtureProvider",
    "InvalidRange",
    "MarketDataError",
    "MarketDataProvider",
    "Quote",
    "SymbolSpec",
    "Timeframe",
    "UnknownSymbol",
    "paper_spec",
]

__version__ = "1.0.0"
