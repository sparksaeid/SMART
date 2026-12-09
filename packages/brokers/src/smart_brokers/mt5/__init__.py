"""MetaTrader5 bridge client, mapping and read-only gateway."""

from smart_brokers.mt5.client import (
    Mt5Client,
    Mt5Credentials,
    Mt5ModuleClient,
    init_error,
    load_mt5_client,
)
from smart_brokers.mt5.gateway import Mt5MonitorGateway
from smart_brokers.mt5.health import CircuitBreaker, CircuitState, HealthSnapshot
from smart_brokers.mt5.mapping import (
    SMART_MAGIC,
    map_account,
    map_candle,
    map_deal,
    map_position,
    map_quote,
    map_symbol_spec,
)
from smart_brokers.mt5.marketdata import Mt5MarketDataProvider

__all__ = [
    "SMART_MAGIC",
    "CircuitBreaker",
    "CircuitState",
    "HealthSnapshot",
    "Mt5Client",
    "Mt5Credentials",
    "Mt5MarketDataProvider",
    "Mt5ModuleClient",
    "Mt5MonitorGateway",
    "init_error",
    "load_mt5_client",
    "map_account",
    "map_candle",
    "map_deal",
    "map_position",
    "map_quote",
    "map_symbol_spec",
]
