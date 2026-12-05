"""Order intent and lifecycle tests."""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any, cast

import pytest
from smart_engine.intents import Close, Modify, Nothing, Open
from smart_engine.orders import OrderLifecycle
from smart_engine.types import OrderStatus, OrderType, Side

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


def intent(**overrides: Any) -> Open:
    values: dict[str, Any] = {
        "symbol": "EURUSD",
        "side": Side.BUY,
        "quantity": Decimal("0.10"),
    }
    values.update(overrides)
    return Open(**values)


def new_order() -> OrderLifecycle:
    return OrderLifecycle.from_intent(intent(), client_order_id="client-1", created_at=NOW)


def test_open_modify_close_and_nothing_intents_validate() -> None:
    assert intent().quantity == Decimal("0.10")
    with pytest.raises(TypeError):
        Open(
            symbol="EURUSD",
            side=Side.BUY,
            quantity=cast(Any, 0.1),
        )
    with pytest.raises(ValueError):
        intent(quantity=Decimal("0"))
    with pytest.raises(ValueError):
        intent(order_type=OrderType.LIMIT)
    with pytest.raises(ValueError):
        intent(stop_loss=Decimal("-1"))

    assert Modify(order_id="order-1", stop_loss=Decimal("1.0")).stop_loss == Decimal("1.0")
    with pytest.raises(ValueError):
        Modify(order_id="order-1")
    with pytest.raises(ValueError):
        Close(position_id="pos-1", quantity=Decimal("0"))
    assert Nothing() == Nothing()

    with pytest.raises(FrozenInstanceError):
        intent().symbol = "GBPUSD"  # type: ignore[misc]


def test_order_lifecycle_happy_path_keeps_a_state_trail() -> None:
    lifecycle = new_order()
    assert lifecycle.client_order_id == "client-1"
    assert lifecycle.order.status is OrderStatus.INTENT
    assert [entry.status for entry in lifecycle.trail] == [OrderStatus.INTENT]

    lifecycle = lifecycle.transition(OrderStatus.RISK_CHECKED, at=NOW + timedelta(seconds=1))
    lifecycle = lifecycle.transition(OrderStatus.SUBMITTED, at=NOW + timedelta(seconds=2))
    lifecycle = lifecycle.transition(
        OrderStatus.PARTIALLY_FILLED,
        at=NOW + timedelta(seconds=3),
        filled_quantity=Decimal("0.04"),
        average_fill_price=Decimal("1.1000"),
    )
    lifecycle = lifecycle.transition(
        OrderStatus.FILLED,
        at=NOW + timedelta(seconds=4),
        average_fill_price=Decimal("1.1005"),
    )

    assert lifecycle.is_terminal
    assert lifecycle.order.filled_quantity == Decimal("0.10")
    assert lifecycle.order.average_fill_price == Decimal("1.1005")
    assert [entry.status for entry in lifecycle.trail] == [
        OrderStatus.INTENT,
        OrderStatus.RISK_CHECKED,
        OrderStatus.SUBMITTED,
        OrderStatus.PARTIALLY_FILLED,
        OrderStatus.FILLED,
    ]


def test_illegal_transitions_and_backwards_time_raise() -> None:
    lifecycle = new_order()
    with pytest.raises(ValueError):
        lifecycle.transition(OrderStatus.FILLED, at=NOW, average_fill_price=Decimal("1.1"))

    lifecycle = lifecycle.transition(OrderStatus.RISK_CHECKED, at=NOW + timedelta(seconds=1))
    lifecycle = lifecycle.transition(OrderStatus.SUBMITTED, at=NOW + timedelta(seconds=2))
    with pytest.raises(ValueError):
        lifecycle.transition(
            OrderStatus.SUBMITTED,
            at=NOW + timedelta(seconds=3),
        )
    with pytest.raises(ValueError):
        lifecycle.transition(
            OrderStatus.CANCELED,
            at=NOW,  # before the last transition
            reason="user canceled",
        )


def test_partial_and_fill_quantities_are_enforced() -> None:
    lifecycle = new_order().transition(OrderStatus.RISK_CHECKED, at=NOW + timedelta(seconds=1))
    lifecycle = lifecycle.transition(OrderStatus.SUBMITTED, at=NOW + timedelta(seconds=2))

    with pytest.raises(ValueError):
        lifecycle.transition(
            OrderStatus.PARTIALLY_FILLED,
            at=NOW + timedelta(seconds=3),
            filled_quantity=Decimal("0.10"),
            average_fill_price=Decimal("1.1"),
        )
    with pytest.raises(ValueError):
        lifecycle.transition(
            OrderStatus.FILLED,
            at=NOW + timedelta(seconds=3),
        )
    with pytest.raises(ValueError):
        lifecycle.transition(
            OrderStatus.REJECTED,
            at=NOW + timedelta(seconds=3),
        )


def test_rejected_and_canceled_require_reasons() -> None:
    rejected = new_order().transition(
        OrderStatus.REJECTED,
        at=NOW + timedelta(seconds=1),
        reason="risk guard",
    )
    assert rejected.is_terminal
    assert rejected.trail[-1].reason == "risk guard"

    canceled = (
        new_order()
        .transition(OrderStatus.RISK_CHECKED, at=NOW + timedelta(seconds=1))
        .transition(OrderStatus.SUBMITTED, at=NOW + timedelta(seconds=2))
        .transition(OrderStatus.CANCELED, at=NOW + timedelta(seconds=3), reason="user")
    )
    assert canceled.order.status is OrderStatus.CANCELED
