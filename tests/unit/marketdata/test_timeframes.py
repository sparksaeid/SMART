"""Higher-timeframe aggregation boundaries and hand-computed merges."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from smart_marketdata.timeframes import AggregationError, aggregate
from smart_marketdata.types import Candle, Timeframe

BASE = datetime(2026, 1, 7, 10, 0, tzinfo=UTC)


def bar(
    index: int,
    *,
    symbol: str = "EURUSD",
    timeframe: Timeframe = Timeframe.M1,
    spread: Decimal | None = Decimal("0.00010"),
) -> Candle:
    open_time = BASE + timedelta(minutes=index)
    value = Decimal("1.10000") + Decimal(index) / 10000
    return Candle(
        symbol=symbol,
        timeframe=timeframe,
        open_time=open_time,
        open=value,
        high=value + Decimal("0.00020"),
        low=value - Decimal("0.00020"),
        close=value + Decimal("0.00005"),
        tick_volume=10,
        spread=spread,
    )


@pytest.mark.parametrize(
    ("target", "expected"),
    [
        (Timeframe.M5, datetime(2026, 1, 7, 10, 35, tzinfo=UTC)),
        (Timeframe.M15, datetime(2026, 1, 7, 10, 30, tzinfo=UTC)),
        (Timeframe.M30, datetime(2026, 1, 7, 10, 30, tzinfo=UTC)),
        (Timeframe.H1, datetime(2026, 1, 7, 10, 0, tzinfo=UTC)),
        (Timeframe.H4, datetime(2026, 1, 7, 8, 0, tzinfo=UTC)),
        (Timeframe.D1, datetime(2026, 1, 7, 0, 0, tzinfo=UTC)),
        (Timeframe.W1, datetime(2026, 1, 5, 0, 0, tzinfo=UTC)),
    ],
)
def test_bucket_boundaries(target: Timeframe, expected: datetime) -> None:
    source = bar(37)
    merged = aggregate([source], target, include_partial=True)
    assert [candle.open_time for candle in merged] == [expected]


def test_m15_merge_is_hand_computed_and_orders_input() -> None:
    source = [bar(index) for index in range(15)]
    source[-1] = bar(14, spread=None)
    merged = aggregate(list(reversed(source)), Timeframe.M15)

    assert len(merged) == 1
    candle = merged[0]
    assert candle.open_time == datetime(2026, 1, 7, 10, 0, tzinfo=UTC)
    assert candle.open == source[0].open
    assert candle.high == source[14].high
    assert candle.low == source[0].low
    assert candle.close == source[14].close
    assert candle.tick_volume == 150
    assert candle.spread == Decimal("0.00010")


def test_partial_buckets_are_dropped_by_default() -> None:
    source = [bar(index) for index in range(16)]
    assert len(aggregate(source, Timeframe.M15)) == 1
    assert len(aggregate(source, Timeframe.M15, include_partial=True)) == 2


def test_daily_cross_midnight_boundary() -> None:
    late = Candle(
        symbol="EURUSD",
        timeframe=Timeframe.M1,
        open_time=datetime(2026, 1, 7, 23, 59, tzinfo=UTC),
        open=Decimal("1.1"),
        high=Decimal("1.1001"),
        low=Decimal("1.0999"),
        close=Decimal("1.1000"),
    )
    midnight = Candle(
        symbol="EURUSD",
        timeframe=Timeframe.M1,
        open_time=datetime(2026, 1, 8, 0, 0, tzinfo=UTC),
        open=Decimal("1.1000"),
        high=Decimal("1.1001"),
        low=Decimal("1.0999"),
        close=Decimal("1.1000"),
    )
    daily = aggregate([late, midnight], Timeframe.D1, include_partial=True)
    assert [candle.open_time for candle in daily] == [
        datetime(2026, 1, 7, tzinfo=UTC),
        datetime(2026, 1, 8, tzinfo=UTC),
    ]


def test_invalid_sources_are_rejected() -> None:
    assert aggregate([], Timeframe.M15) == []
    with pytest.raises(AggregationError, match="higher than M1"):
        aggregate([bar(0)], Timeframe.M1)
    with pytest.raises(AggregationError, match="one symbol"):
        aggregate([bar(0), bar(1, symbol="GBPUSD")], Timeframe.M15)
    with pytest.raises(AggregationError, match="source must be M1"):
        aggregate([bar(0, timeframe=Timeframe.M5)], Timeframe.M15)
