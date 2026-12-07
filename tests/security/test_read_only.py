"""Monitor gateways expose no trade surface; the guard raises and audits."""

from __future__ import annotations

from decimal import Decimal

import pytest
from smart_brokers import (
    AccessLevel,
    BrokerAccountInfo,
    BrokerError,
    MonitorGateway,
    ReadOnlyViolation,
    SimulatedGateway,
    SimulatedTradeGateway,
    TradeGateway,
    require_trade_access,
)
from smart_brokers.mt5 import Mt5MonitorGateway
from smart_core.money import ZERO

FORBIDDEN = {"place_order", "modify_position", "close_position"}


def account() -> BrokerAccountInfo:
    from datetime import UTC, datetime

    return BrokerAccountInfo(
        login=12345678,
        server="AronMarkets-Demo",
        currency="USD",
        balance=Decimal("1000"),
        equity=Decimal("1000"),
        margin_used=ZERO,
        free_margin=Decimal("1000"),
        leverage=100,
        trade_allowed=False,
        as_of=datetime(2026, 12, 7, 9, 0, tzinfo=UTC),
    )


def test_monitor_classes_have_no_trade_methods() -> None:
    for cls in (Mt5MonitorGateway, SimulatedGateway, MonitorGateway):
        assert FORBIDDEN.isdisjoint(dir(cls)), cls


def test_trade_classes_do_expose_the_trade_surface() -> None:
    for cls in (SimulatedTradeGateway, TradeGateway):
        assert FORBIDDEN.issubset(dir(cls)), cls


def test_monitor_instance_rejects_attribute_access() -> None:
    gateway = SimulatedGateway(account=account())
    assert gateway.access_level is AccessLevel.MONITOR
    assert not isinstance(gateway, TradeGateway)
    for name in FORBIDDEN:
        with pytest.raises(AttributeError):
            getattr(gateway, name)


def test_guard_raises_and_audits_a_monitor_violation() -> None:
    events: list[str] = []
    with pytest.raises(ReadOnlyViolation):
        require_trade_access(SimulatedGateway(account=account()), audit=events.append)
    assert events == ["read_only_violation"]
    assert issubclass(ReadOnlyViolation, BrokerError)


def test_guard_returns_a_trade_gateway_unchanged() -> None:
    gateway = SimulatedTradeGateway(account=account())
    assert require_trade_access(gateway) is gateway
    assert gateway.access_level is AccessLevel.TRADE
