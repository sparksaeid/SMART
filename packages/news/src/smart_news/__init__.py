"""Economic news provider, normalization and gate ports."""

__version__ = "1.0.1"

from smart_news.gate import NewsGate, NewsGateState, NewsSettings, currencies_for_symbols
from smart_news.normalize import NewsEvent, NewsSchemaError, normalize_events, normalize_feed
from smart_news.provider import (
    FOREX_FACTORY_URL,
    CacheEntry,
    ForexFactoryFeed,
    MemoryNewsCache,
    NewsCache,
    NewsProvider,
    NewsProviderError,
)

__all__ = [
    "FOREX_FACTORY_URL",
    "CacheEntry",
    "ForexFactoryFeed",
    "MemoryNewsCache",
    "NewsCache",
    "NewsEvent",
    "NewsGate",
    "NewsGateState",
    "NewsProvider",
    "NewsProviderError",
    "NewsSchemaError",
    "NewsSettings",
    "currencies_for_symbols",
    "normalize_events",
    "normalize_feed",
]
