"""Engine type and Decimal policy tests."""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any, cast

import pytest
from smart_core.money import decimal_value, from_minor_units, money, to_minor_units
from smart_engine.types import (
    AccountSnapshot,
    Candle,
    Fill,
    Order,
    OrderStatus,
    OrderType,
    Position,
    Side,
    SymbolSpec,
    Timeframe,
)

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


def candle(**overrides: Any) -> Candle:
    values: dict[str, Any] = {
        "symbol": "EURUSD",
        "timeframe": Timeframe.M15,
        "open_time": NOW,
        "open": Decimal("1.1000"),
        "high": Decimal("1.1020"),
        "low": Decimal("1.0990"),
        "close": Decimal("1.1010"),
        "tick_volume": 100,
        "spread": Decimal("0.0002"),
    }
    values.update(overrides)
    return Candle(**values)


def spec(**overrides: Any) -> SymbolSpec:
    values: dict[str, Any] = {
        "symbol": "EURUSD",
        "digits": 5,
        "point": Decimal("0.00001"),
        "contract_size": Decimal("100000"),
        "min_lot": Decimal("0.01"),
        "max_lot": Decimal("100"),
        "lot_step": Decimal("0.01"),
        "margin_rate": Decimal("0.01"),
    }
    values.update(overrides)
    return SymbolSpec(**values)


def order(**overrides: Any) -> Order:
    values: dict[str, Any] = {
        "client_order_id": "order-1",
        "symbol": "EURUSD",
        "side": Side.BUY,
        "order_type": OrderType.MARKET,
        "quantity": Decimal("0.10"),
        "created_at": NOW,
    }
    values.update(overrides)
    return Order(**values)


def test_decimal_policy_rejects_float_and_non_finite() -> None:
    assert money("1.25") == Decimal("1.25")
    assert money(2) == Decimal("2")
    assert decimal_value(Decimal("0.1")) == Decimal("0.1")
    with pytest.raises(TypeError):
        money(1.5)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        money(True)
    with pytest.raises(ValueError):
        money(Decimal("NaN"))
    with pytest.raises(ValueError):
        decimal_value(Decimal("Infinity"))


def test_minor_units_round_trip() -> None:
    assert to_minor_units("12.34") == 1234
    assert from_minor_units(1234) == Decimal("12.34")
    with pytest.raises(TypeError):
        from_minor_units(1.5)  # type: ignore[arg-type]


def test_candle_is_frozen_and_normalizes_decimal_inputs() -> None:
    value = candle(open=cast(Any, 1), low=Decimal("0.9990"), close=cast(Any, "1.0010"))
    assert isinstance(value.open, Decimal)
    assert value.close == Decimal("1.0010")
    assert value.close_time == NOW + timedelta(minutes=15)

    with pytest.raises(FrozenInstanceError):
        value.close = Decimal("2")  # type: ignore[misc]


def test_candle_validates_ohlc_and_timestamps() -> None:
    with pytest.raises(TypeError):
        candle(open=1.1)
    with pytest.raises(ValueError):
        candle(high=Decimal("1.0"))
    with pytest.raises(ValueError):
        candle(open_time=datetime(2026, 12, 5, 12, 0, tzinfo=UTC).replace(tzinfo=None))
    with pytest.raises(ValueError):
        candle(spread=Decimal("-0.1"))


def test_symbol_spec_validates_contract_rules() -> None:
    value = spec()
    assert value.min_lot == Decimal("0.01")
    with pytest.raises(ValueError):
        spec(point=Decimal("0"))
    with pytest.raises(ValueError):
        spec(max_lot=Decimal("0.001"))
    with pytest.raises(ValueError):
        spec(margin_rate=Decimal("1.1"))
    with pytest.raises(ValueError):
        spec(digits=11)


def test_order_requires_price_only_for_non_market_types() -> None:
    assert order().price is None
    with pytest.raises(ValueError):
        order(order_type=OrderType.LIMIT)
    assert order(order_type=OrderType.LIMIT, price=Decimal("1.1")).price == Decimal("1.1")
    with pytest.raises(ValueError):
        order(quantity=Decimal("0"))
    with pytest.raises(ValueError):
        order(quantity=Decimal("0.1"), filled_quantity=Decimal("0.2"))
    with pytest.raises(ValueError):
        order(created_at=datetime(2026, 12, 5, 12, 0, tzinfo=UTC).replace(tzinfo=None))
    assert order(status=OrderStatus.RISK_CHECKED).status is OrderStatus.RISK_CHECKED


def test_fill_position_and_account_validate_money_boundaries() -> None:
    fill = Fill(
        order_id="order-1",
        symbol="EURUSD",
        side=Side.BUY,
        quantity=Decimal("0.10"),
        price=Decimal("1.1000"),
        occurred_at=NOW,
        commission=Decimal("0.50"),
    )
    assert fill.commission == Decimal("0.50")
    with pytest.raises(ValueError):
        Fill(
            order_id="order-1",
            symbol="EURUSD",
            side=Side.BUY,
            quantity=Decimal("0.10"),
            price=Decimal("1.1000"),
            occurred_at=NOW,
            commission=Decimal("-0.01"),
        )

    position = Position(
        position_id="pos-1",
        symbol="EURUSD",
        side=Side.BUY,
        quantity=Decimal("0.10"),
        average_price=Decimal("1.1000"),
        opened_at=NOW,
    )
    assert position.quantity == Decimal("0.10")
    with pytest.raises(ValueError):
        Position(
            position_id="pos-1",
            symbol="EURUSD",
            side=Side.BUY,
            quantity=Decimal("0"),
            average_price=Decimal("1.1000"),
            opened_at=NOW,
        )

    account = AccountSnapshot(
        balance=Decimal("1000"),
        equity=Decimal("1010"),
        margin_used=Decimal("100"),
        free_margin=Decimal("910"),
        floating_pnl=Decimal("10"),
        as_of=NOW,
    )
    assert account.currency == "USD"
    with pytest.raises(ValueError):
        AccountSnapshot(
            balance=Decimal("1000"),
            equity=Decimal("1010"),
            margin_used=Decimal("-1"),
            free_margin=Decimal("910"),
            floating_pnl=Decimal("10"),
            as_of=NOW,
        )


def test_timeframes_have_explicit_durations() -> None:
    assert Timeframe.M15.duration == timedelta(minutes=15)
    assert Timeframe.H4.duration == timedelta(hours=4)
    assert Timeframe.W1.duration == timedelta(weeks=1)
