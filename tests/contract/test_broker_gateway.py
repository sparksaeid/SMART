"""BrokerGateway contract on the simulated monitor and trade adapters."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from smart_brokers import (
    AccessLevel,
    AuthError,
    BrokerAccountInfo,
    BrokerDeal,
    BrokerPosition,
    BrokerSide,
    DealEntry,
    DealSource,
    Disconnected,
    InvalidRequest,
    MonitorGateway,
    OrderRequest,
    PositionNotFound,
    SimulatedGateway,
    SimulatedTradeGateway,
    TradeGateway,
    UnknownSymbol,
)
from smart_marketdata.types import Quote, SymbolSpec

START = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)


def account() -> BrokerAccountInfo:
    return BrokerAccountInfo(
        login=12345678,
        server="AronMarkets-Demo",
        currency="USD",
        balance=Decimal("1000.00"),
        equity=Decimal("1000.00"),
        margin_used=Decimal("0"),
        free_margin=Decimal("1000.00"),
        leverage=100,
        trade_allowed=False,
        as_of=START,
    )


def position() -> BrokerPosition:
    return BrokerPosition(
        position_id="pos-1",
        symbol="EURUSD",
        side=BrokerSide.BUY,
        volume=Decimal("0.10"),
        open_price=Decimal("1.10000"),
        current_price=Decimal("1.10100"),
        floating_pnl=Decimal("10.00"),
        opened_at=START,
        stop_loss=Decimal("1.09500"),
        take_profit=Decimal("1.10500"),
    )


def deal() -> BrokerDeal:
    return BrokerDeal(
        deal_id="deal-1",
        position_id="pos-1",
        symbol="EURUSD",
        side=BrokerSide.BUY,
        entry=DealEntry.OUT,
        volume=Decimal("0.10"),
        price=Decimal("1.10100"),
        profit=Decimal("10.00"),
        closed_at=START + timedelta(hours=1),
        commission=Decimal("-0.20"),
        source=DealSource.SMART,
    )


def spec() -> SymbolSpec:
    return SymbolSpec(
        symbol="EURUSD",
        digits=5,
        point=Decimal("0.00001"),
        contract_size=Decimal("100000"),
        min_lot=Decimal("0.01"),
        max_lot=Decimal("10"),
        lot_step=Decimal("0.01"),
        margin_rate=Decimal("0.01"),
    )


def quote() -> Quote:
    return Quote(
        symbol="EURUSD",
        bid=Decimal("1.10000"),
        ask=Decimal("1.10012"),
        time=START,
    )


def monitor_gateway() -> SimulatedGateway:
    return SimulatedGateway(
        account=account(),
        positions=[position()],
        deals=[deal()],
        specs={"EURUSD": spec()},
        quotes={"EURUSD": quote()},
    )


def trade_gateway() -> SimulatedTradeGateway:
    return SimulatedTradeGateway(
        account=account(),
        specs={"EURUSD": spec()},
        quotes={"EURUSD": quote()},
    )


def test_monitor_contract_is_read_only_and_exact() -> None:
    gateway = monitor_gateway()

    with pytest.raises(Disconnected):
        asyncio.run(gateway.get_account())

    asyncio.run(gateway.connect())
    assert gateway.connected
    assert asyncio.run(gateway.get_account()) == account()
    assert asyncio.run(gateway.get_positions()) == [position()]
    assert asyncio.run(gateway.get_symbol_spec("eurusd")) == spec()
    assert asyncio.run(gateway.get_quote("eurusd")) == quote()

    window = asyncio.run(gateway.get_history(START, START + timedelta(hours=2)))
    assert window == [deal()]
    assert asyncio.run(gateway.get_history(START, START + timedelta(hours=1))) == []

    asyncio.run(gateway.disconnect())
    with pytest.raises(Disconnected):
        asyncio.run(gateway.get_positions())


def test_monitor_gateway_has_no_trade_surface() -> None:
    gateway = monitor_gateway()

    assert gateway.access_level is AccessLevel.MONITOR
    assert isinstance(gateway, MonitorGateway)
    assert not isinstance(gateway, TradeGateway)
    for method in ("place_order", "modify_position", "close_position"):
        assert not hasattr(gateway, method)


def test_trade_gateway_round_trip() -> None:
    gateway = trade_gateway()
    asyncio.run(gateway.connect())

    assert gateway.access_level is AccessLevel.TRADE
    assert isinstance(gateway, TradeGateway)

    receipt = asyncio.run(
        gateway.place_order(
            OrderRequest(
                symbol="EURUSD",
                side=BrokerSide.BUY,
                volume=Decimal("0.02"),
                stop_loss=Decimal("1.09500"),
                take_profit=Decimal("1.10500"),
            )
        )
    )
    assert receipt.price == Decimal("1.10012")
    assert receipt.volume == Decimal("0.02")
    assert receipt.retcode == 10009

    positions = asyncio.run(gateway.get_positions())
    assert len(positions) == 1
    assert positions[0].position_id == receipt.position_id
    assert positions[0].stop_loss == Decimal("1.09500")

    asyncio.run(
        gateway.modify_position(
            receipt.position_id,
            stop_loss=Decimal("1.09600"),
        )
    )
    assert asyncio.run(gateway.get_positions())[0].stop_loss == Decimal("1.09600")

    closed = asyncio.run(gateway.close_position(receipt.position_id))
    assert closed.price == Decimal("1.10000")
    assert asyncio.run(gateway.get_positions()) == []

    history = asyncio.run(gateway.get_history(START, START + timedelta(hours=1)))
    assert [item.entry for item in history] == [DealEntry.IN, DealEntry.OUT]
    assert history[-1].profit == Decimal("-0.24")


def test_typed_errors_and_validation() -> None:
    gateway = monitor_gateway()
    asyncio.run(gateway.connect())

    with pytest.raises(UnknownSymbol):
        asyncio.run(gateway.get_symbol_spec("XAUUSD"))
    with pytest.raises(UnknownSymbol):
        asyncio.run(gateway.get_quote("XAUUSD"))
    with pytest.raises(InvalidRequest, match="timezone-aware"):
        asyncio.run(gateway.get_history(START.replace(tzinfo=None), START))
    with pytest.raises(InvalidRequest, match="before start"):
        asyncio.run(gateway.get_history(START + timedelta(hours=1), START))

    failing = SimulatedGateway(
        account=account(),
        connect_error=AuthError("broker rejected the credentials"),
    )
    with pytest.raises(AuthError):
        asyncio.run(failing.connect())

    trader = trade_gateway()
    asyncio.run(trader.connect())
    with pytest.raises(InvalidRequest, match="multiple"):
        asyncio.run(
            trader.place_order(
                OrderRequest(symbol="EURUSD", side=BrokerSide.BUY, volume=Decimal("0.015"))
            )
        )
    with pytest.raises(InvalidRequest, match="between"):
        asyncio.run(
            trader.place_order(
                OrderRequest(symbol="EURUSD", side=BrokerSide.BUY, volume=Decimal("0.001"))
            )
        )
    with pytest.raises(InvalidRequest, match="stop_loss or take_profit"):
        asyncio.run(trader.modify_position("missing"))
    with pytest.raises(PositionNotFound):
        asyncio.run(trader.close_position("missing"))
