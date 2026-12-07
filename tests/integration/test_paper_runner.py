"""Paper runner: quotes -> closed bars -> shared engine, with no broker gateway."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from smart_engine.context import Context
from smart_engine.intents import Close, Intent, Nothing, Open
from smart_engine.types import OrderStatus, Side, SymbolSpec
from smart_marketdata.types import Quote, Timeframe
from smart_worker.paper import runner as runner_module
from smart_worker.paper.runner import PaperRunError, PaperRunner

START = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
SYMBOL = "EURUSD"


class BuyThenClose:
    def __init__(self) -> None:
        self.bars = 0

    def on_bar(self, context: Context) -> list[Intent]:
        self.bars += 1
        if self.bars == 1:
            return [Open(symbol=context.symbol, side=Side.BUY, quantity=Decimal("0.10"))]
        if self.bars == 3 and context.position is not None:
            return [Close(position_id=context.position.position_id)]
        return [Nothing()]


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


def quote(minute: int, second: int, mid: str, symbol: str = SYMBOL) -> Quote:
    middle = Decimal(mid)
    tick = Decimal("0.0001")
    return Quote(
        symbol=symbol,
        bid=middle - tick,
        ask=middle + tick,
        time=START.replace(minute=minute, second=second),
    )


def quotes() -> list[Quote]:
    return [
        quote(0, 5, "1.1001"),
        quote(10, 0, "1.1003"),
        quote(15, 1, "1.1011"),
        quote(25, 0, "1.1013"),
        quote(30, 1, "1.1021"),
        quote(40, 0, "1.1023"),
        quote(45, 1, "1.1031"),
        quote(50, 0, "1.1033"),
    ]


async def feed(items: Sequence[Quote]) -> AsyncIterator[Quote]:
    for item in items:
        yield item


def runner() -> PaperRunner:
    return PaperRunner(
        symbol=SYMBOL,
        timeframe=Timeframe.M15,
        spec=spec(),
        strategy=BuyThenClose(),
    )


async def test_quotes_produce_closed_bars_and_engine_trades() -> None:
    seen: list[Decimal] = []
    result = await runner().run(
        feed(quotes()), on_bar=lambda bar, account: seen.append(account.equity)
    )

    assert [bar.open_time.minute for bar in result.bars] == [0, 15, 30]
    assert [(bar.open, bar.high, bar.low, bar.close) for bar in result.bars] == [
        (
            Decimal("1.1001"),
            Decimal("1.1003"),
            Decimal("1.1001"),
            Decimal("1.1003"),
        ),
        (
            Decimal("1.1011"),
            Decimal("1.1013"),
            Decimal("1.1011"),
            Decimal("1.1013"),
        ),
        (
            Decimal("1.1021"),
            Decimal("1.1023"),
            Decimal("1.1021"),
            Decimal("1.1023"),
        ),
    ]
    assert [bar.spread for bar in result.bars] == [Decimal("0.0002")] * 3
    assert [bar.tick_volume for bar in result.bars] == [2, 2, 2]
    assert len(seen) == 3
    assert [order.order.status for order in result.orders] == [
        OrderStatus.FILLED,
        OrderStatus.FILLED,
    ]
    assert [event.event_type.value for event in result.events].count("order") == 2
    assert result.final.balance == Decimal("10018.0000")
    assert result.final.equity == Decimal("10018.0000")
    assert result.source == "paper"


async def test_partial_bar_is_never_emitted() -> None:
    result = await runner().run(feed(quotes()))

    assert len(result.bars) == 3
    assert result.bars[-1].open_time == START.replace(minute=30)
    assert result.bars[-1].close_time == START.replace(minute=45)


async def test_wrong_symbol_is_rejected() -> None:
    with pytest.raises(ValueError, match="quote symbol GBPUSD"):
        await runner().run(feed([quote(0, 5, "1.1001", symbol="GBPUSD")]))


async def test_backwards_quotes_are_rejected_by_the_live_clock() -> None:
    with pytest.raises(ValueError, match="moved backwards"):
        await runner().run(feed([quote(15, 1, "1.1011"), quote(5, 0, "1.1003")]))


async def test_stream_without_a_closed_bar_raises() -> None:
    with pytest.raises(PaperRunError, match="no closed bars"):
        await runner().run(feed([quote(0, 5, "1.1001")]))


def test_runner_has_no_broker_dependency() -> None:
    source = Path(runner_module.__file__).read_text(encoding="utf-8")

    assert "smart_brokers" not in source
    assert "BrokerGateway" not in source
