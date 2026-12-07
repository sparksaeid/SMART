"""Risk, session and news gates block identically in backtest and paper."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from dataclasses import replace
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal

from smart_engine.context import Context
from smart_engine.gates import EntryGate, GateDecision
from smart_engine.intents import Intent, Open
from smart_engine.sessions import SessionConfig, SessionGate, SessionWindow
from smart_engine.simulator import SimulationResult, Simulator
from smart_engine.types import Candle, Side, SymbolSpec, Timeframe
from smart_marketdata.types import Quote
from smart_marketdata.types import Timeframe as MarketTimeframe
from smart_news.gate import NewsGate, NewsSettings
from smart_news.normalize import NewsEvent
from smart_risk import CompositeEntryGate, RiskGuard, SizingMode, context_state
from smart_risk.presets import STANDARD
from smart_worker.paper.runner import PaperRunner, PaperRunResult

START = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
SYMBOL = "EURUSD"


class BuyEachBar:
    def on_bar(self, context: Context) -> list[Intent]:
        return [Open(symbol=context.symbol, side=Side.BUY, quantity=Decimal("0.01"))]


def spec() -> SymbolSpec:
    return SymbolSpec(
        symbol=SYMBOL,
        digits=5,
        point=Decimal("0.00001"),
        contract_size=Decimal("100000"),
        min_lot=Decimal("0.01"),
        max_lot=Decimal("100"),
        lot_step=Decimal("0.01"),
        margin_rate=Decimal("0.01"),
    )


def candles() -> list[Candle]:
    rows = []
    for index in range(3):
        opened = Decimal("1.1000") + Decimal(index) * Decimal("0.0100")
        rows.append(
            Candle(
                symbol=SYMBOL,
                timeframe=Timeframe.M15,
                open_time=START + timedelta(minutes=15 * index),
                open=opened,
                high=opened + Decimal("0.0020"),
                low=opened - Decimal("0.0020"),
                close=opened + Decimal("0.0010"),
                spread=Decimal("0.0002"),
            )
        )
    return rows


def quotes() -> list[Quote]:
    rows = []
    for candle in candles():
        for offset, price in (
            (0, candle.open),
            (4, candle.high),
            (8, candle.low),
            (12, candle.close),
        ):
            rows.append(
                Quote(
                    symbol=SYMBOL,
                    bid=price - Decimal("0.0001"),
                    ask=price + Decimal("0.0001"),
                    time=candle.open_time + timedelta(minutes=offset, seconds=5),
                )
            )
    rows.append(
        Quote(
            symbol=SYMBOL,
            bid=Decimal("1.1299"),
            ask=Decimal("1.1301"),
            time=START + timedelta(minutes=45, seconds=5),
        )
    )
    return rows


async def feed(items: Sequence[Quote]) -> AsyncIterator[Quote]:
    for item in items:
        yield item


async def run_both(gate: EntryGate) -> tuple[SimulationResult, PaperRunResult, list[GateDecision]]:
    decisions: list[GateDecision] = []

    def observe(_intent: Open, decision: GateDecision) -> None:
        decisions.append(decision)

    batch = Simulator(
        spec=spec(),
        strategy=BuyEachBar(),
        candles=candles(),
        initial_balance=Decimal("10000"),
        entry_gate=gate,
        on_gate=observe,
    ).run()
    paper = await PaperRunner(
        symbol=SYMBOL,
        timeframe=MarketTimeframe.M15,
        spec=spec(),
        strategy=BuyEachBar(),
        entry_gate=gate,
        on_gate=observe,
    ).run(feed(quotes()))
    return batch, paper, decisions


def assert_parity(batch: SimulationResult, paper: PaperRunResult) -> None:
    assert [(order.order.client_order_id, order.order.status) for order in paper.orders] == [
        (order.order.client_order_id, order.order.status) for order in batch.orders
    ]
    assert [
        (event.event_type, event.occurred_at, dict(event.payload)) for event in paper.events
    ] == [(event.event_type, event.occurred_at, dict(event.payload)) for event in batch.events]
    assert paper.final == batch.final


async def test_session_gate_blocks_identically() -> None:
    gate = CompositeEntryGate(
        sessions=SessionGate(
            SessionConfig(
                "UTC",
                {0: (SessionWindow(time(8), time(9)),)},
            )
        )
    )
    batch, paper, decisions = await run_both(gate)

    assert_parity(batch, paper)
    assert all(decision.allowed is False for decision in decisions)
    assert all(order.order.status.value == "rejected" for order in paper.orders)
    assert paper.final.balance == Decimal("10000")


async def test_news_gate_blocks_identically() -> None:
    event = NewsEvent(
        event_id="cpi",
        time_utc=START + timedelta(minutes=10),
        currency="USD",
        impact="high",
        title="CPI",
    )
    gate = CompositeEntryGate(
        news=NewsGate([event]),
        news_settings=NewsSettings(minutes_before=30, minutes_after=30),
    )
    batch, paper, decisions = await run_both(gate)

    assert_parity(batch, paper)
    assert any(decision.allowed is False for decision in decisions)
    assert len(paper.orders) == len(batch.orders)


async def test_risk_gate_modifies_quantity_identically() -> None:
    profile = replace(
        STANDARD,
        sizing_mode=SizingMode.FIXED_LOTS,
        sizing_value=Decimal("0.05"),
        require_stop_loss=False,
    )
    gate = CompositeEntryGate(
        risk=RiskGuard(profile),
        spec=spec(),
        state=context_state,
    )
    batch, paper, decisions = await run_both(gate)

    assert_parity(batch, paper)
    assert decisions[0].quantity == Decimal("0.05")
    assert any(order.order.quantity == Decimal("0.05") for order in paper.orders)
