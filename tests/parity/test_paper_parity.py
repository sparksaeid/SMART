"""Paper replay and the batch engine must make identical decisions and fills."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from smart_engine.context import Context
from smart_engine.intents import Close, Intent, Nothing, Open
from smart_engine.simulator import Simulator
from smart_engine.types import Candle, Side, SymbolSpec, Timeframe
from smart_marketdata.types import Quote
from smart_marketdata.types import Timeframe as MarketTimeframe
from smart_worker.paper.runner import PaperRunner

START = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
SYMBOL = "EURUSD"


class BuyThenClose:
    def __init__(self) -> None:
        self.bars = 0

    def on_bar(self, context: Context) -> list[Intent]:
        self.bars += 1
        if self.bars == 1:
            return [Open(symbol=context.symbol, side=Side.BUY, quantity=Decimal("0.10"))]
        if self.bars == 2 and context.position is not None:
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


def candles() -> list[Candle]:
    result = []
    for index in range(3):
        opened = Decimal("1.1000") + Decimal(index) * Decimal("0.0100")
        result.append(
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
    return result


def quotes() -> list[Quote]:
    result: list[Quote] = []
    for candle in candles():
        for offset, price in (
            (0, candle.open),
            (4, candle.high),
            (8, candle.low),
            (12, candle.close),
        ):
            result.append(
                Quote(
                    symbol=SYMBOL,
                    bid=price - Decimal("0.0001"),
                    ask=price + Decimal("0.0001"),
                    time=candle.open_time + timedelta(minutes=offset, seconds=5),
                )
            )
    result.append(
        Quote(
            symbol=SYMBOL,
            bid=Decimal("1.1299"),
            ask=Decimal("1.1301"),
            time=START + timedelta(minutes=45, seconds=5),
        )
    )
    return result


async def feed(items: Sequence[Quote]) -> AsyncIterator[Quote]:
    for item in items:
        yield item


async def test_paper_replay_matches_the_batch_engine() -> None:
    batch = Simulator(
        spec=spec(),
        strategy=BuyThenClose(),
        candles=candles(),
        initial_balance=Decimal("10000"),
    ).run()
    paper = await PaperRunner(
        symbol=SYMBOL,
        timeframe=MarketTimeframe.M15,
        spec=spec(),
        strategy=BuyThenClose(),
    ).run(feed(quotes()))

    assert [bar.open_time for bar in paper.bars] == [candle.open_time for candle in candles()]
    assert [order.order.status for order in paper.orders] == [
        order.order.status for order in batch.orders
    ]
    assert [order.order.client_order_id for order in paper.orders] == [
        order.order.client_order_id for order in batch.orders
    ]
    assert [(event.event_type, event.occurred_at, event.payload) for event in paper.events] == [
        (event.event_type, event.occurred_at, event.payload) for event in batch.events
    ]
    assert paper.final == batch.final
