"""Deterministic simulator tests with a simple stateful strategy."""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from smart_engine.context import Context
from smart_engine.intents import Close, Intent, Open
from smart_engine.simulator import SimulationResult, Simulator
from smart_engine.types import Candle, OrderStatus, Side, SymbolSpec, Timeframe

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


class BuyThenClose:
    def __init__(self) -> None:
        self.opened = False

    def on_bar(self, context: Context) -> list[Intent]:
        if not self.opened:
            self.opened = True
            return [Open(symbol=context.symbol, side=Side.BUY, quantity=Decimal("0.10"))]
        if context.position is not None:
            return [Close(position_id=context.position.position_id)]
        return []


class RejectRisk:
    def approve(self, intent: Open, context: Context) -> bool:
        return False


def spec() -> SymbolSpec:
    return SymbolSpec(
        symbol="EURUSD",
        digits=5,
        point=Decimal("0.00001"),
        contract_size=Decimal("100000"),
        min_lot=Decimal("0.01"),
        max_lot=Decimal("100"),
        lot_step=Decimal("0.01"),
        margin_rate=Decimal("0.01"),
    )


def candles() -> list[Candle]:
    closes = ("1.1000", "1.1100", "1.1200")
    return [
        Candle(
            symbol="EURUSD",
            timeframe=Timeframe.M15,
            open_time=NOW + timedelta(minutes=15 * index),
            open=Decimal(close),
            high=Decimal(close) + Decimal("0.0010"),
            low=Decimal(close) - Decimal("0.0010"),
            close=Decimal(close),
        )
        for index, close in enumerate(closes)
    ]


def signature(result: SimulationResult) -> list[tuple[int, str, datetime, dict[str, object]]]:
    return [
        (event.sequence, event.event_type.value, event.occurred_at, dict(event.payload))
        for event in result.events
    ]


def test_simulator_is_deterministic_for_the_same_fixture() -> None:
    first = Simulator(spec=spec(), strategy=BuyThenClose(), candles=candles()).run()
    second = Simulator(spec=spec(), strategy=BuyThenClose(), candles=candles()).run()

    assert signature(first) == signature(second)
    assert first.final == second.final
    assert first.final.equity == Decimal("1100.0000")
    assert first.final.balance == Decimal("1100.0000")
    assert len(first.orders) == 2
    assert all(order.order.status is OrderStatus.FILLED for order in first.orders)
    assert [event.event_type.value for event in first.events[:4]] == [
        "signal",
        "order",
        "fill",
        "equity",
    ]
    with pytest.raises(FrozenInstanceError):
        first.final.balance = Decimal("0")  # type: ignore[misc]


def test_risk_rejection_prevents_a_fill() -> None:
    result = Simulator(
        spec=spec(),
        strategy=BuyThenClose(),
        candles=candles(),
        risk=RejectRisk(),
    ).run()

    assert result.final.equity == Decimal("1000.0000")
    assert result.final.balance == Decimal("1000.0000")
    assert len(result.orders) == 1
    assert result.orders[0].order.status is OrderStatus.REJECTED
    assert result.orders[0].trail[-1].reason == "risk_rejected"
    assert [event.event_type.value for event in result.events] == [
        "signal",
        "order",
        "signal",
        "signal",
    ]


def test_simulator_requires_candles() -> None:
    with pytest.raises(ValueError):
        Simulator(spec=spec(), strategy=BuyThenClose(), candles=[])


def test_step_matches_the_batch_run_on_the_same_candles() -> None:
    batch = Simulator(spec=spec(), strategy=BuyThenClose(), candles=candles()).run()
    streaming = Simulator(spec=spec(), strategy=BuyThenClose())
    for candle in candles():
        streaming.step(candle)
    stepped = streaming.result()

    assert signature(stepped) == signature(batch)
    assert stepped.final == batch.final
    assert [order.order.status for order in stepped.orders] == [
        order.order.status for order in batch.orders
    ]


def test_on_bar_receives_each_closed_bar_snapshot() -> None:
    seen: list[tuple[datetime, Decimal]] = []
    result = Simulator(
        spec=spec(),
        strategy=BuyThenClose(),
        candles=candles(),
        on_bar=lambda snapshot, at: seen.append((at, snapshot.equity)),
    ).run()

    assert [at for at, _ in seen] == [candle.close_time for candle in candles()]
    assert seen[-1][1] == result.final.equity
