"""Recorded MetaTrader5 fixture mapping and read-only gateway contract."""

from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest
from smart_brokers.errors import (
    AuthError,
    BrokerError,
    BrokerTimeout,
    Disconnected,
    InvalidRequest,
    UnknownSymbol,
)
from smart_brokers.mt5 import (
    Mt5Credentials,
    Mt5MonitorGateway,
    init_error,
    map_account,
    map_deal,
    map_position,
    map_quote,
    map_symbol_spec,
)
from smart_brokers.types import BrokerSide, DealEntry, DealSource
from smart_marketdata.symbols import BrokerConfig, SymbolRegistry
from smart_marketdata.types import Timeframe

START = datetime(2026, 12, 7, 8, 34, tzinfo=UTC)


def account_info() -> SimpleNamespace:
    return SimpleNamespace(
        login=12345678,
        server="AronMarkets-Demo",
        currency="USD",
        balance=1000.0,
        equity=1001.5,
        margin=100.0,
        margin_free=901.5,
        leverage=100,
        trade_allowed=True,
    )


def position_info() -> SimpleNamespace:
    return SimpleNamespace(
        ticket=47572437,
        time=int(START.timestamp()),
        type=0,
        volume=0.01,
        price_open=1.08299,
        price_current=1.08310,
        sl=0.0,
        tp=1.09,
        profit=0.11,
        symbol="EURUSD.",
    )


def deal_info() -> SimpleNamespace:
    return SimpleNamespace(
        ticket=47572438,
        position_id=47572437,
        time=int((START + timedelta(minutes=5)).timestamp()),
        type=0,
        entry=1,
        magic=26_000,
        volume=0.01,
        price=1.08310,
        commission=-0.02,
        swap=0.0,
        profit=0.11,
        symbol="EURUSD.",
    )


def symbol_info() -> SimpleNamespace:
    return SimpleNamespace(
        name="EURUSD.",
        digits=5,
        point=1e-05,
        contract_size=100000.0,
        volume_min=0.01,
        volume_max=10.0,
        volume_step=0.01,
        margin_initial=1083.0,
        currency_profit="USD",
    )


def tick_info() -> SimpleNamespace:
    return SimpleNamespace(
        time=int(START.timestamp()),
        time_msc=int(START.timestamp() * 1000),
        bid=1.08300,
        ask=1.08302,
    )


def registry() -> SymbolRegistry:
    return SymbolRegistry(
        {
            "aron": BrokerConfig(
                id="aron",
                name="Aron",
                suffixes=(".",),
                symbols=("EURUSD",),
            )
        }
    )


class FakeClient:
    def __init__(
        self,
        *,
        initialize_ok: bool = True,
        account_missing: bool = False,
        account: Any | None = None,
        positions: list[Any] | None = None,
        deals: list[Any] | None = None,
        spec: Any | None = None,
        tick: Any | None = None,
        rates: list[Any] | None = None,
    ) -> None:
        self.initialize_ok = initialize_ok
        self.account = None if account_missing else account or account_info()
        self.positions = positions if positions is not None else [position_info()]
        self.deals = deals if deals is not None else [deal_info()]
        self.spec = spec if spec is not None else symbol_info()
        self.tick = tick if tick is not None else tick_info()
        self.rates = rates or []
        self.init_kwargs: dict[str, Any] = {}
        self.selected: list[tuple[str, bool]] = []
        self.history_args: tuple[datetime, datetime] | None = None
        self.rates_args: tuple[str, int, datetime, datetime] | None = None
        self.shutdown_called = False

    def initialize(
        self,
        *,
        path: str,
        login: int,
        password: str,
        server: str,
        timeout: int,
        portable: bool,
    ) -> bool:
        self.init_kwargs = {
            "path": path,
            "login": login,
            "password": password,
            "server": server,
            "timeout": timeout,
            "portable": portable,
        }
        return self.initialize_ok

    def last_error(self) -> tuple[int, str]:
        return (0, "ok") if self.initialize_ok else (-6, "Authorization failed")

    def account_info(self) -> Any | None:
        return self.account

    def positions_get(self) -> list[Any] | None:
        return self.positions

    def history_deals_get(self, start: datetime, end: datetime) -> list[Any] | None:
        self.history_args = (start, end)
        return self.deals

    def copy_rates_range(
        self, symbol: str, timeframe: int, start: datetime, end: datetime
    ) -> list[Any] | None:
        self.rates_args = (symbol, timeframe, start, end)
        return self.rates

    def symbol_info(self, symbol: str) -> Any | None:
        return self.spec if symbol == "EURUSD." else None

    def symbol_info_tick(self, symbol: str) -> Any | None:
        return self.tick if symbol == "EURUSD." else None

    def symbol_select(self, symbol: str, enable: bool) -> bool:
        self.selected.append((symbol, enable))
        return True

    def shutdown(self) -> None:
        self.shutdown_called = True


def credentials() -> Mt5Credentials:
    return Mt5Credentials(
        login=12345678,
        password="not-logged-secret",
        server="AronMarkets-Demo",
        terminal_path="/opt/smart/prefix",
    )


def gateway(client: FakeClient) -> Mt5MonitorGateway:
    return Mt5MonitorGateway(
        client,
        credentials(),
        symbols=registry(),
        clock=lambda: START,
    )


def test_candles_map_from_mt5_rates() -> None:
    client = FakeClient(
        rates=[
            SimpleNamespace(
                time=START.timestamp(),
                open=1.1000,
                high=1.1010,
                low=1.0990,
                close=1.1005,
                tick_volume=12,
                spread=2,
            )
        ]
    )
    adapter = gateway(client)

    async def scenario() -> None:
        await adapter.connect()
        rows = await adapter.get_candles(
            "EURUSD",
            Timeframe.M1,
            START,
            START + timedelta(minutes=1),
        )
        assert client.rates_args is not None
        assert client.rates_args[0] == "EURUSD."
        assert client.rates_args[1] == 1
        assert len(rows) == 1
        assert rows[0].symbol == "EURUSD"
        assert rows[0].open_time == START
        assert rows[0].close == Decimal("1.1005")
        assert rows[0].tick_volume == 12

    asyncio.run(scenario())


def test_request_bounds_are_converted_to_server_time() -> None:
    client = FakeClient()
    adapter = Mt5MonitorGateway(
        client,
        credentials(),
        symbols=registry(),
        clock=lambda: START,
        server_utc_offset=timedelta(hours=2),
    )

    async def scenario() -> None:
        await adapter.connect()
        await adapter.get_candles("EURUSD", Timeframe.M1, START, START + timedelta(minutes=1))
        await adapter.get_history(START, START + timedelta(hours=1))

    asyncio.run(scenario())
    assert client.rates_args is not None
    assert client.rates_args[2] == START + timedelta(hours=2)
    assert client.rates_args[3] == START + timedelta(hours=2, minutes=1)
    assert client.history_args == (START + timedelta(hours=2), START + timedelta(hours=3))


def test_recorded_account_position_and_deal_mapping() -> None:
    account = map_account(account_info(), as_of=START)
    assert account.login == 12345678
    assert account.balance == Decimal("1000.0")
    assert account.equity == Decimal("1001.5")
    assert account.margin_used == Decimal("100.0")
    assert account.free_margin == Decimal("901.5")
    assert account.leverage == 100
    assert account.trade_allowed is True

    position = map_position(position_info(), symbol="EURUSD")
    assert position.position_id == "47572437"
    assert position.side is BrokerSide.BUY
    assert position.volume == Decimal("0.01")
    assert position.stop_loss is None
    assert position.take_profit == Decimal("1.09")
    assert position.floating_pnl == Decimal("0.11")

    deal = map_deal(deal_info(), symbol="EURUSD")
    assert deal.entry is DealEntry.OUT
    assert deal.source is DealSource.SMART
    assert deal.profit == Decimal("0.11")
    assert deal.commission == Decimal("-0.02")


def test_symbol_spec_and_quote_mapping() -> None:
    spec = map_symbol_spec(
        symbol_info(),
        symbol="EURUSD",
        leverage=100,
        price=Decimal("1.083"),
    )
    assert spec.digits == 5
    assert spec.contract_size == Decimal("100000.0")
    assert spec.min_lot == Decimal("0.01")
    assert spec.margin_rate == Decimal("0.01")

    quote = map_quote(tick_info(), symbol="EURUSD")
    assert quote.bid == Decimal("1.083")
    assert quote.ask == Decimal("1.08302")
    assert quote.time == START


def test_symbol_spec_uses_the_vendor_trade_contract_size() -> None:
    info = symbol_info()
    info.trade_contract_size = 100000.0
    spec = map_symbol_spec(info, symbol="EURUSD", leverage=100, price=Decimal("1.083"))
    assert spec.contract_size == Decimal("100000.0")


def test_server_time_offset_is_removed_from_quotes() -> None:
    quote = map_quote(
        tick_info(),
        symbol="EURUSD",
        server_utc_offset=timedelta(hours=2),
    )
    assert quote.time == START - timedelta(hours=2)


def test_init_errors_are_typed() -> None:
    assert isinstance(init_error(-6, "auth failed"), AuthError)
    assert isinstance(init_error(-10004, "timeout"), BrokerTimeout)
    assert isinstance(init_error(-10002, "no connection"), Disconnected)
    assert type(init_error(-1, "unknown")) is BrokerError


def test_gateway_maps_reads_and_resolves_the_broker_suffix() -> None:
    client = FakeClient()
    adapter = gateway(client)

    assert adapter.access_level.value == "monitor"
    with pytest.raises(Disconnected):
        asyncio.run(adapter.get_account())

    async def scenario() -> None:
        await adapter.connect()
        account = await adapter.get_account()
        positions = await adapter.get_positions()
        history = await adapter.get_history(START, START + timedelta(hours=1))
        spec = await adapter.get_symbol_spec("eurusd")
        quote = await adapter.get_quote("eurusd")
        await adapter.disconnect()

        assert account.login == 12345678
        assert positions[0].symbol == "EURUSD"
        assert history[0].symbol == "EURUSD"
        assert spec.symbol == "EURUSD"
        assert quote.symbol == "EURUSD"

    asyncio.run(scenario())
    assert client.init_kwargs["path"] == "/opt/smart/prefix"
    assert client.init_kwargs["login"] == 12345678
    assert client.init_kwargs["server"] == "AronMarkets-Demo"
    assert client.selected == [("EURUSD.", True)]
    assert client.history_args == (START, START + timedelta(hours=1))
    assert client.shutdown_called is True


def test_gateway_auth_failure_disconnect_and_unknown_symbol() -> None:
    failing = FakeClient(initialize_ok=False)
    with pytest.raises(AuthError):
        asyncio.run(gateway(failing).connect())

    offline = FakeClient(account_missing=True)
    adapter = gateway(offline)

    async def unavailable() -> None:
        await adapter.connect()
        with pytest.raises(Disconnected):
            await adapter.get_account()
        with pytest.raises(UnknownSymbol):
            await adapter.get_quote("XAUUSD")

    asyncio.run(unavailable())


def test_credentials_repr_hides_the_password() -> None:
    assert "not-logged-secret" not in repr(credentials())


def test_no_quote_is_a_typed_error() -> None:
    tick = tick_info()
    tick.bid = 0.0
    with pytest.raises(InvalidRequest):
        map_quote(tick, symbol="EURUSD")


def test_slow_call_times_out_as_a_typed_error() -> None:
    class SlowClient(FakeClient):
        def account_info(self) -> Any | None:
            time.sleep(0.6)
            return super().account_info()

    adapter = Mt5MonitorGateway(
        SlowClient(),
        credentials(),
        symbols=registry(),
        timeout=0.2,
    )

    async def scenario() -> None:
        await adapter.connect()
        with pytest.raises(BrokerTimeout):
            await adapter.get_account()

    asyncio.run(scenario())
