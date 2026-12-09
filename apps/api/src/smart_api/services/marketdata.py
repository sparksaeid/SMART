"""Market data provider fallbacks for the API process."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from datetime import timedelta

from smart_brokers.errors import BrokerError
from smart_brokers.mt5.client import Mt5Client, Mt5Credentials, load_mt5_client
from smart_brokers.mt5.gateway import Mt5MonitorGateway
from smart_brokers.mt5.marketdata import Mt5MarketDataProvider
from smart_core.config import Settings
from smart_marketdata.provider import MarketDataError
from smart_marketdata.symbols import SymbolRegistry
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


def build_mt5_data_provider(settings: Settings) -> Mt5MarketDataProvider | None:
    if not settings.mt5_data_configured:
        return None
    client: Mt5Client
    if settings.mt5_bridge_configured:
        from smart_worker.terminals.bridge import BridgeMt5Client, SocketBridgeChannel

        client = BridgeMt5Client(
            SocketBridgeChannel.lazy(
                settings.mt5_bridge_host,
                settings.mt5_bridge_port,
                timeout=settings.mt5_data_timeout_ms / 1000 + 5.0,
            )
        )
    else:
        try:
            client = load_mt5_client()
        except BrokerError:
            return None
    gateway = Mt5MonitorGateway(
        client,
        Mt5Credentials(
            login=settings.mt5_data_login,
            password=settings.mt5_data_password.get_secret_value(),
            server=settings.mt5_data_server,
            terminal_path=settings.mt5_data_terminal_path,
            timeout_ms=settings.mt5_data_timeout_ms,
        ),
        symbols=SymbolRegistry.from_yaml(settings.brokers_config_path),
        broker_id=settings.mt5_data_broker,
        timeout=settings.mt5_data_timeout_ms / 1000,
        server_utc_offset=timedelta(hours=settings.mt5_server_utc_offset_hours),
    )
    return Mt5MarketDataProvider(gateway, poll_seconds=settings.mt5_data_poll_seconds)
