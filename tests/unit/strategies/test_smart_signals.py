"""Smart v1.0.0 signal tests: crossovers, filters and state."""

from __future__ import annotations

import importlib
import sys
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from smart_engine.context import Context, MarketDataView
from smart_engine.types import AccountSnapshot, Candle, Position, Side, SymbolSpec, Timeframe
from smart_strategy_sdk import Nothing, Open

VERSION_DIR = Path("packages/strategies/smart/v1_0_0")
sys.path.insert(0, str(VERSION_DIR))
params_module = importlib.import_module("params")
strategy_module = importlib.import_module("strategy")
SmartParams = params_module.SmartParams
SmartStrategy = strategy_module.SmartStrategy

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


def candles_from_closes(closes: list[str]) -> list[Candle]:
    result: list[Candle] = []
    for index, close in enumerate(closes):
        value = Decimal(close)
        result.append(
            Candle(
                symbol="EURUSD",
                timeframe=Timeframe.M15,
                open_time=NOW + timedelta(minutes=15 * index),
                open=value,
                high=value + Decimal("0.0005"),
                low=value - Decimal("0.0005"),
                close=value,
            )
        )
    return result


def context_at(
    candles: list[Candle],
    index: int,
    *,
    position: Position | None = None,
) -> Context:
    now = candles[index].close_time
    return Context(
        view=MarketDataView.from_candles(candles),
        symbol="EURUSD",
        timeframe=Timeframe.M15,
        now=now,
        account=AccountSnapshot(
            balance=Decimal("1000"),
            equity=Decimal("1000"),
            margin_used=Decimal("0"),
            free_margin=Decimal("1000"),
            floating_pnl=Decimal("0"),
            as_of=now,
        ),
        position=position,
    )


def opens(strategy: Any, candles: list[Candle]) -> list[tuple[int, Open]]:
    found: list[tuple[int, Open]] = []
    for index in range(len(candles)):
        for intent in strategy.on_bar(context_at(candles, index)):
            if isinstance(intent, Open):
                found.append((index, intent))
    return found


def test_crossover_emits_buy_then_sell() -> None:
    strategy = SmartStrategy(
        SmartParams(
            fast_ema=2,
            slow_ema=3,
            atr_period=2,
            atr_multiplier=0.5,
            tp_rr=1.0,
            use_trend_filter=False,
        )
    )
    candles = candles_from_closes(["3", "2", "1", "2", "3", "4", "3", "2", "1", "2"])

    found = opens(strategy, candles)
    assert [(index, intent.side) for index, intent in found] == [
        (4, Side.BUY),
        (7, Side.SELL),
    ]
    assert all(intent.quantity == Decimal("0.01") for _, intent in found)


def test_direction_filter_blocks_the_other_side() -> None:
    candles = candles_from_closes(["3", "2", "1", "2", "3", "4", "3", "2", "1", "2"])
    long_only = SmartStrategy(
        SmartParams(
            fast_ema=2,
            slow_ema=3,
            atr_period=2,
            atr_multiplier=0.5,
            tp_rr=1.0,
            use_trend_filter=False,
            direction="long",
        )
    )
    short_only = SmartStrategy(
        SmartParams(
            fast_ema=2,
            slow_ema=3,
            atr_period=2,
            atr_multiplier=0.5,
            tp_rr=1.0,
            use_trend_filter=False,
            direction="short",
        )
    )

    assert [intent.side for _, intent in opens(long_only, candles)] == [Side.BUY]
    assert [intent.side for _, intent in opens(short_only, candles)] == [Side.SELL]


class FakeContext:
    def __init__(
        self,
        *,
        fast: str,
        slow: str,
        trend: str,
        close: str,
        position: Position | None = None,
    ) -> None:
        self._ema = {
            2: Decimal(fast),
            3: Decimal(slow),
            50: Decimal(trend),
        }
        self._close = Decimal(close)
        self.position = position
        self.symbol = "EURUSD"
        self.timeframe = Timeframe.M15
        self.now = NOW
        self.symbol_spec = SymbolSpec(
            symbol="EURUSD",
            digits=5,
            point=Decimal("0.00001"),
            contract_size=Decimal("100000"),
            min_lot=Decimal("0.01"),
            max_lot=Decimal("100"),
            lot_step=Decimal("0.01"),
            margin_rate=Decimal("0.01"),
        )

    def ema(self, period: int) -> Decimal | None:
        return self._ema.get(period)

    def atr(self, period: int) -> Decimal | None:
        del period
        return Decimal("0.0010")

    def bar(self, offset: int = 0) -> Any:
        del offset
        return SimpleNamespace(close=self._close, spread=Decimal("0.0001"))


def trend_strategy() -> Any:
    return SmartStrategy(
        SmartParams(
            fast_ema=2,
            slow_ema=3,
            atr_period=2,
            use_trend_filter=True,
            trend_ema=50,
        )
    )


def test_trend_filter_requires_price_and_rising_trend_for_long() -> None:
    rising = trend_strategy()
    rising.on_bar(cast(Context, FakeContext(fast="1", slow="2", trend="1", close="1.0")))
    intents = rising.on_bar(
        cast(Context, FakeContext(fast="3", slow="2", trend="1.5", close="1.6"))
    )
    assert len(intents) == 1
    assert isinstance(intents[0], Open)
    assert intents[0].side is Side.BUY

    falling = trend_strategy()
    falling.on_bar(cast(Context, FakeContext(fast="1", slow="2", trend="2", close="2.1")))
    blocked = falling.on_bar(
        cast(Context, FakeContext(fast="3", slow="2", trend="1.5", close="1.4"))
    )
    assert len(blocked) == 1
    assert isinstance(blocked[0], Nothing)


def test_one_position_per_symbol_blocks_new_entries() -> None:
    strategy = trend_strategy()
    strategy.on_bar(cast(Context, FakeContext(fast="1", slow="2", trend="1", close="1.0")))
    position = Position(
        position_id="pos-1",
        symbol="EURUSD",
        side=Side.BUY,
        quantity=Decimal("0.01"),
        average_price=Decimal("1.0"),
        opened_at=NOW,
    )
    intents = strategy.on_bar(
        cast(
            Context,
            FakeContext(fast="3", slow="2", trend="1.5", close="1.6", position=position),
        )
    )
    assert intents == [Nothing()]


def test_state_round_trips_previous_emas() -> None:
    strategy = trend_strategy()
    strategy.on_bar(cast(Context, FakeContext(fast="1", slow="2", trend="1", close="1.0")))
    state = strategy.get_state()
    assert state["prev_fast"] == "1"
    assert state["prev_slow"] == "2"
    assert state["prev_trend"] == "1"

    restored = trend_strategy()
    restored.set_state(state)
    assert restored.get_state() == state
    assert restored.on_bar is not None
    with pytest.raises(ValueError):
        restored.set_state({"state_version": 99})
