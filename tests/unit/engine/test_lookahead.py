"""Look-ahead canary and closed-bar visibility tests."""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from smart_engine.context import Context, LookAheadError, MarketDataView
from smart_engine.types import AccountSnapshot, Candle, Timeframe

NOW = datetime(2026, 12, 5, 12, 30, tzinfo=UTC)


def candle(index: int, close: str) -> Candle:
    open_time = datetime(2026, 12, 5, 12, 0, tzinfo=UTC) + timedelta(minutes=15 * index)
    value = Decimal(close)
    return Candle(
        symbol="EURUSD",
        timeframe=Timeframe.M15,
        open_time=open_time,
        open=value,
        high=value + Decimal("0.001"),
        low=value - Decimal("0.001"),
        close=value,
    )


def account() -> AccountSnapshot:
    return AccountSnapshot(
        balance=Decimal("1000"),
        equity=Decimal("1000"),
        margin_used=Decimal("0"),
        free_margin=Decimal("1000"),
        floating_pnl=Decimal("0"),
        as_of=NOW,
    )


def view() -> MarketDataView:
    return MarketDataView.from_candles([candle(0, "1"), candle(1, "2"), candle(2, "3")])


def context(data_view: MarketDataView) -> Context:
    return Context(
        view=data_view,
        symbol="EURUSD",
        timeframe=Timeframe.M15,
        now=NOW,
        account=account(),
    )


def test_only_closed_bars_are_visible() -> None:
    data = view()
    assert [c.close for c in data.bars("EURUSD", Timeframe.M15, NOW, 10)] == [
        Decimal(1),
        Decimal(2),
    ]
    assert [c.close for c in data.bars("EURUSD", Timeframe.M15, NOW, 1)] == [Decimal(2)]
    assert [c.close for c in data.visible("EURUSD", Timeframe.M15, NOW)] == [
        Decimal(1),
        Decimal(2),
    ]
    with pytest.raises(ValueError):
        data.bars("EURUSD", Timeframe.M15, NOW, 0)


def test_future_offsets_raise_a_typed_lookahead_error() -> None:
    data = view()
    ctx = context(data)

    assert ctx.bar(0).close == Decimal(2)
    assert ctx.bar(-1).close == Decimal(1)
    with pytest.raises(LookAheadError):
        ctx.bar(1)
    with pytest.raises(IndexError):
        ctx.bar(-10)


def test_canary_strategy_cannot_read_the_next_bar() -> None:
    data = view()
    ctx = context(data)

    def canary(current: Context) -> Decimal:
        return current.bar(1).close

    with pytest.raises(LookAheadError):
        canary(ctx)


def test_context_indicators_use_only_closed_bars() -> None:
    data = view()
    ctx = context(data)

    assert ctx.sma(2) == Decimal("1.5")
    assert ctx.ema(2) == Decimal("1.5")
    assert ctx.sma(10) is None

    later = Context(
        view=data,
        symbol="EURUSD",
        timeframe=Timeframe.M15,
        now=NOW + timedelta(minutes=15),
        account=account(),
    )
    assert later.sma(2) == Decimal("2.5")


def test_data_view_is_ordered_and_context_is_frozen() -> None:
    first = candle(1, "2")
    second = candle(0, "1")
    with pytest.raises(ValueError):
        MarketDataView.from_candles([first, second])
    with pytest.raises(ValueError):
        MarketDataView.from_candles([candle(0, "1"), candle(0, "2")])

    ctx = context(view())
    with pytest.raises(FrozenInstanceError):
        ctx.position = None  # type: ignore[misc]
