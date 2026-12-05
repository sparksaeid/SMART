"""Causal indicator tests with hand-computed values and prefix guarantees."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any, cast

import pytest
from smart_engine.indicators import atr, ema, rsi, sma
from smart_engine.types import Candle, Timeframe

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


def candles(rows: list[tuple[str, str, str, str, str]]) -> list[Candle]:
    return [
        Candle(
            symbol="EURUSD",
            timeframe=Timeframe.M15,
            open_time=NOW + timedelta(minutes=15 * index),
            open=Decimal(open_value),
            high=Decimal(high),
            low=Decimal(low),
            close=Decimal(close),
        )
        for index, (open_value, high, low, close, _) in enumerate(rows)
    ]


def test_sma_hand_value_and_warmup() -> None:
    values = [Decimal(value) for value in ("1", "2", "3", "4", "5")]
    assert sma(values, 3) == [None, None, Decimal("2"), Decimal("3"), Decimal("4")]
    assert sma(values, 1) == values
    assert sma(values[:2], 3) == [None, None]


def test_ema_seeds_with_sma_then_smooths() -> None:
    values = [Decimal(value) for value in ("1", "2", "3", "4", "5")]
    assert ema(values, 3) == [None, None, Decimal("2"), Decimal("3"), Decimal("4")]
    assert ema(values, 1) == values


def test_atr_uses_true_range_and_wilder_smoothing() -> None:
    values = candles(
        [
            ("9", "10", "8", "9", "0"),
            ("10", "11", "9", "10", "0"),
            ("11", "12", "10", "11", "0"),
        ]
    )
    assert atr(values, 2) == [None, None, Decimal("2")]

    gap = candles(
        [
            ("9", "10", "8", "9", "0"),
            ("14", "15", "13", "14", "0"),
            ("14", "15", "13", "14", "0"),
        ]
    )
    # TR1 = max(2, |15-9|=6, |13-9|=4) = 6; TR2 = 2; ATR(2) = 4.
    assert atr(gap, 2) == [None, None, Decimal("4")]


def test_rsi_hand_values_and_flat_series() -> None:
    up = [Decimal(value) for value in ("1", "2", "3", "4", "5")]
    assert rsi(up, 2) == [None, None, Decimal(100), Decimal(100), Decimal(100)]

    down = [Decimal(value) for value in ("5", "4", "3", "2", "1")]
    assert rsi(down, 2) == [None, None, Decimal(0), Decimal(0), Decimal(0)]

    flat = [Decimal(2), Decimal(2), Decimal(2)]
    assert rsi(flat, 2) == [None, None, Decimal(50)]


def test_indicator_prefixes_do_not_change_with_future_data() -> None:
    base = [Decimal(value) for value in ("1", "2", "3", "2", "4", "5", "6")]
    extended = [*base, Decimal("1000")]

    assert sma(base, 3) == sma(extended, 3)[: len(base)]
    assert ema(base, 3) == ema(extended, 3)[: len(base)]
    assert rsi(base, 3) == rsi(extended, 3)[: len(base)]

    rows = candles(
        [
            ("1", "2", "0.5", "1", "0"),
            ("1", "3", "0.5", "2", "0"),
            ("2", "4", "1", "3", "0"),
            ("3", "5", "2", "4", "0"),
        ]
    )
    future = candles([("4", "100", "3.5", "99", "0")])
    assert atr(rows, 2) == atr([*rows, *future], 2)[: len(rows)]


def test_indicator_input_validation() -> None:
    with pytest.raises(ValueError):
        sma([Decimal(1)], 0)
    with pytest.raises(ValueError):
        rsi([Decimal(1), Decimal(2)], 1)
    with pytest.raises(TypeError):
        sma([cast(Any, 1.5)], 2)
    assert atr([], 2) == []
    with pytest.raises(ValueError):
        atr([], 1)
