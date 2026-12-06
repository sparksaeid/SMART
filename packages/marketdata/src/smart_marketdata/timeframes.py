"""Deterministic higher-timeframe aggregation from closed M1 candles."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from smart_marketdata.types import Candle, Timeframe

_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


class AggregationError(ValueError):
    """The requested aggregation is not supported."""


def aggregate(
    candles: Sequence[Candle],
    target: Timeframe,
    *,
    include_partial: bool = False,
) -> list[Candle]:
    if target is Timeframe.M1:
        raise AggregationError("target must be higher than M1")
    if not candles:
        return []
    symbol = candles[0].symbol
    if any(candle.symbol != symbol for candle in candles):
        raise AggregationError("all candles must share one symbol")
    if any(candle.timeframe is not Timeframe.M1 for candle in candles):
        raise AggregationError("aggregation source must be M1")

    buckets: dict[datetime, list[Candle]] = {}
    for candle in sorted(candles, key=lambda item: item.open_time):
        buckets.setdefault(_bucket_start(candle.open_time, target), []).append(candle)

    result: list[Candle] = []
    for start in sorted(buckets):
        items = buckets[start]
        last_close = max(item.close_time for item in items)
        if not include_partial and last_close < start + target.duration:
            continue
        result.append(_merge(symbol, target, start, items))
    return result


def _bucket_start(value: datetime, target: Timeframe) -> datetime:
    if target is Timeframe.D1:
        return value.replace(hour=0, minute=0, second=0, microsecond=0)
    if target is Timeframe.W1:
        day = value.replace(hour=0, minute=0, second=0, microsecond=0)
        return day - timedelta(days=day.weekday())
    minutes = int((value - _EPOCH).total_seconds() // 60)
    size = int(target.duration.total_seconds() // 60)
    return _EPOCH + timedelta(minutes=(minutes // size) * size)


def _merge(
    symbol: str,
    target: Timeframe,
    start: datetime,
    items: list[Candle],
) -> Candle:
    spread = next(
        (candle.spread for candle in reversed(items) if candle.spread is not None),
        None,
    )
    return Candle(
        symbol=symbol,
        timeframe=target,
        open_time=start,
        open=items[0].open,
        high=max(candle.high for candle in items),
        low=min(candle.low for candle in items),
        close=items[-1].close,
        tick_volume=sum(candle.tick_volume for candle in items),
        spread=spread,
    )
