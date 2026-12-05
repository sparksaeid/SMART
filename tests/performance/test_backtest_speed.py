"""One-year M15 performance budget for the deterministic simulator."""

from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from smart_engine.context import Context
from smart_engine.intents import Close, Intent, Nothing, Open
from smart_engine.simulator import Simulator
from smart_engine.types import Candle, Side, SymbolSpec, Timeframe

pytestmark = pytest.mark.slow

BARS = 365 * 24 * 4
START = datetime(2025, 1, 1, tzinfo=UTC)


class Swing:
    def __init__(self) -> None:
        self.count = 0

    def on_bar(self, context: Context) -> Intent:
        self.count += 1
        if context.position is None and self.count % 8 == 1:
            return Open(symbol=context.symbol, side=Side.BUY, quantity=Decimal("0.10"))
        if context.position is not None:
            return Close(position_id=context.position.position_id)
        return Nothing()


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


def generate_candles() -> list[Candle]:
    candles: list[Candle] = []
    price = Decimal("1.10000")
    for index in range(BARS):
        close = price + Decimal(index % 50 - 25) / Decimal("100000")
        candles.append(
            Candle(
                symbol="EURUSD",
                timeframe=Timeframe.M15,
                open_time=START + timedelta(minutes=15 * index),
                open=price,
                high=max(price, close) + Decimal("0.00050"),
                low=min(price, close) - Decimal("0.00050"),
                close=close,
            )
        )
        price = close
    return candles


@pytest.mark.slow
def test_one_year_m15_backtest_under_ten_seconds(capsys: Any) -> None:
    bars = generate_candles()
    started = time.perf_counter()
    result = Simulator(spec=spec(), strategy=Swing(), candles=bars).run()
    elapsed = time.perf_counter() - started
    with capsys.disabled():
        print(
            f"PERF one_year_m15 bars={len(bars)} events={len(result.events)} "
            f"orders={len(result.orders)} elapsed={elapsed:.3f}s "
            f"equity={result.final.equity}"
        )
    assert elapsed < 10.0
    assert len(result.events) >= len(bars)
