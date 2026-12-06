"""Simulator intent-list, protection and intrabar exit tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from smart_engine.context import Context
from smart_engine.events import EventType
from smart_engine.intents import Intent, ModifyPosition, Nothing, Open
from smart_engine.simulator import SimulationResult, Simulator
from smart_engine.types import Candle, Side, SymbolSpec, Timeframe

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)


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


def candles(rows: list[tuple[str, str, str, str]]) -> list[Candle]:
    result: list[Candle] = []
    for index, (open_, high, low, close) in enumerate(rows):
        result.append(
            Candle(
                symbol="EURUSD",
                timeframe=Timeframe.M15,
                open_time=NOW + timedelta(minutes=15 * index),
                open=Decimal(open_),
                high=Decimal(high),
                low=Decimal(low),
                close=Decimal(close),
            )
        )
    return result


def order_statuses(result: SimulationResult) -> list[str]:
    return [
        str(event.payload["status"])
        for event in result.events
        if event.event_type is EventType.ORDER
    ]


def exit_price(result: SimulationResult, order_id: str) -> Decimal:
    for event in result.events:
        if event.event_type is EventType.FILL and event.payload["order_id"] == order_id:
            return Decimal(event.payload["price"])
    raise AssertionError(f"missing fill for {order_id}")


class StopStrategy:
    def __init__(self, *, take_profit: str | None = None) -> None:
        self.opened = False
        self.take_profit = Decimal(take_profit) if take_profit is not None else None

    def on_bar(self, context: Context) -> list[Intent]:
        if self.opened:
            return []
        self.opened = True
        return [
            Nothing(),
            Open(
                symbol=context.symbol,
                side=Side.BUY,
                quantity=Decimal("0.10"),
                stop_loss=Decimal("1.0990"),
                take_profit=self.take_profit,
            ),
        ]


class ModifyStrategy:
    def __init__(self, stop_loss: str) -> None:
        self.phase = 0
        self.stop_loss = Decimal(stop_loss)

    def on_bar(self, context: Context) -> list[Intent]:
        if self.phase == 0:
            self.phase = 1
            return [
                Open(
                    symbol=context.symbol,
                    side=Side.BUY,
                    quantity=Decimal("0.10"),
                    stop_loss=Decimal("1.0980"),
                )
            ]
        if self.phase == 1 and context.position is not None:
            self.phase = 2
            return [
                ModifyPosition(
                    position_id=context.position.position_id,
                    stop_loss=self.stop_loss,
                )
            ]
        return []


def test_list_intents_execute_and_stop_loss_exits_at_the_stop() -> None:
    rows = [
        ("1.1000", "1.1005", "1.0995", "1.1000"),
        ("1.1000", "1.1010", "1.0980", "1.0990"),
        ("1.0990", "1.0995", "1.0985", "1.0990"),
    ]
    result = Simulator(spec=spec(), strategy=StopStrategy(), candles=candles(rows)).run()

    assert order_statuses(result) == ["filled", "exit_stop_loss"]
    assert exit_price(result, "exit-pos-000001") == Decimal("1.0990")
    assert result.final.balance == Decimal("990")
    assert result.final.equity == Decimal("990")
    assert len(result.orders) == 1


def test_take_profit_exits_at_the_target() -> None:
    rows = [
        ("1.1000", "1.1005", "1.0995", "1.1000"),
        ("1.1000", "1.1035", "1.0995", "1.1020"),
        ("1.1020", "1.1025", "1.1015", "1.1020"),
    ]
    result = Simulator(
        spec=spec(),
        strategy=StopStrategy(take_profit="1.1030"),
        candles=candles(rows),
    ).run()

    assert order_statuses(result) == ["filled", "exit_take_profit"]
    assert exit_price(result, "exit-pos-000001") == Decimal("1.1030")
    assert result.final.balance == Decimal("1030")


def test_modify_position_tightens_the_stop_before_the_exit() -> None:
    rows = [
        ("1.1000", "1.1005", "1.0995", "1.1000"),
        ("1.1000", "1.1030", "1.0995", "1.1025"),
        ("1.1025", "1.1025", "1.1015", "1.1018"),
    ]
    result = Simulator(
        spec=spec(),
        strategy=ModifyStrategy(stop_loss="1.1020"),
        candles=candles(rows),
    ).run()

    assert order_statuses(result) == ["filled", "modified", "exit_stop_loss"]
    assert exit_price(result, "exit-pos-000001") == Decimal("1.1020")
    assert result.final.balance == Decimal("1020")


def test_invalid_protection_is_ignored_and_the_original_stop_holds() -> None:
    rows = [
        ("1.1000", "1.1005", "1.0995", "1.1000"),
        ("1.1000", "1.1030", "1.0995", "1.1025"),
        ("1.1018", "1.1020", "1.0970", "1.0985"),
    ]
    result = Simulator(
        spec=spec(),
        strategy=ModifyStrategy(stop_loss="1.2000"),
        candles=candles(rows),
    ).run()

    assert order_statuses(result) == ["filled", "exit_stop_loss"]
    assert exit_price(result, "exit-pos-000001") == Decimal("1.0980")
    assert result.final.balance == Decimal("980")
