"""Golden simulator signature and replay-vs-backtest parity."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from smart_core.money import ZERO
from smart_engine.context import Context
from smart_engine.execution import ExecutionResult, SimulatedExecution
from smart_engine.intents import Close, Intent, Nothing, Open
from smart_engine.simulator import SimulationResult, Simulator
from smart_engine.types import Candle, Order, Side, SymbolSpec, Timeframe

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


class BuyThenClose:
    def __init__(self) -> None:
        self.opened = False

    def on_bar(self, context: Context) -> Intent:
        if not self.opened:
            self.opened = True
            return Open(symbol=context.symbol, side=Side.BUY, quantity=Decimal("0.10"))
        if context.position is not None:
            return Close(position_id=context.position.position_id)
        return Nothing()


class BrokerBackedReplay:
    """Fake live adapter that delegates to the deterministic fill path and records calls."""

    def __init__(self, spec: SymbolSpec) -> None:
        self.inner = SimulatedExecution(spec)
        self.calls: list[tuple[str, type[object]]] = []

    def execute(
        self,
        order: Order,
        candle: Candle,
        *,
        spread: Decimal = ZERO,
        slippage: Decimal = ZERO,
    ) -> ExecutionResult:
        result = self.inner.execute(order, candle, spread=spread, slippage=slippage)
        self.calls.append((order.client_order_id, type(result)))
        return result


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


def snapshot(result: SimulationResult) -> list[tuple[int, str, datetime, dict[str, object]]]:
    return [
        (event.sequence, event.event_type.value, event.occurred_at, dict(event.payload))
        for event in result.events
    ]


def test_golden_fixture_signature_is_stable() -> None:
    result = Simulator(spec=spec(), strategy=BuyThenClose(), candles=candles()).run()

    equity_events = [
        event.payload["equity"] for event in result.events if event.event_type.value == "equity"
    ]
    assert equity_events == [Decimal("1000.0000"), Decimal("1100.0000")]
    assert [event.event_type.value for event in result.events] == [
        "signal",
        "order",
        "fill",
        "equity",
        "signal",
        "order",
        "fill",
        "equity",
        "signal",
    ]


def test_replay_adapter_has_zero_diff_from_backtest() -> None:
    replay = BrokerBackedReplay(spec())
    backtest = Simulator(spec=spec(), strategy=BuyThenClose(), candles=candles()).run()
    replayed = Simulator(
        spec=spec(),
        strategy=BuyThenClose(),
        candles=candles(),
        execution=replay,
    ).run()

    assert snapshot(backtest) == snapshot(replayed)
    assert backtest.final == replayed.final
    assert [order.order.status for order in backtest.orders] == [
        order.order.status for order in replayed.orders
    ]
    assert len(replay.calls) == 2
