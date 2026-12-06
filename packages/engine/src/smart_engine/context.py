"""Read-only market view and strategy context with an explicit look-ahead guard."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from itertools import pairwise

from smart_engine.indicators import atr, ema, rsi, sma
from smart_engine.types import AccountSnapshot, Candle, Position, SymbolSpec, Timeframe

SeriesKey = tuple[str, Timeframe]


class LookAheadError(RuntimeError):
    """Raised when strategy code asks for a bar that has not closed yet."""


def _utc(value: datetime, *, field: str = "now") -> datetime:
    if value.tzinfo is None:
        raise ValueError(f"{field} must be timezone-aware")
    return value.astimezone(UTC)


def _last(values: list[Decimal | None]) -> Decimal | None:
    return values[-1] if values else None


@dataclass(frozen=True, slots=True)
class MarketDataView:
    _series: Mapping[SeriesKey, tuple[Candle, ...]]
    _close_times: Mapping[SeriesKey, tuple[datetime, ...]] = field(
        init=False,
        default_factory=dict,
        repr=False,
        compare=False,
    )

    def __post_init__(self) -> None:
        series_map: dict[SeriesKey, tuple[Candle, ...]] = {}
        close_map: dict[SeriesKey, tuple[datetime, ...]] = {}
        for key, candles in self._series.items():
            series = tuple(candles)
            symbol, timeframe = key
            for candle in series:
                if candle.symbol != symbol or candle.timeframe != timeframe:
                    raise ValueError("candle does not match its series key")
            if any(
                current.open_time >= following.open_time for current, following in pairwise(series)
            ):
                raise ValueError("candles must be strictly ordered by open_time")
            series_map[key] = series
            close_map[key] = tuple(candle.close_time for candle in series)
        object.__setattr__(self, "_series", series_map)
        object.__setattr__(self, "_close_times", close_map)

    @classmethod
    def from_candles(cls, candles: Sequence[Candle]) -> MarketDataView:
        grouped: dict[SeriesKey, list[Candle]] = {}
        for candle in candles:
            grouped.setdefault((candle.symbol, candle.timeframe), []).append(candle)
        return cls({key: tuple(value) for key, value in grouped.items()})

    def _closed_index(self, symbol: str, timeframe: Timeframe, now: datetime) -> int:
        key = (symbol, timeframe)
        close_times = self._close_times.get(key)
        if not close_times:
            return 0
        return bisect_right(close_times, _utc(now))

    def visible(self, symbol: str, timeframe: Timeframe, now: datetime) -> tuple[Candle, ...]:
        key = (symbol, timeframe)
        index = self._closed_index(symbol, timeframe, now)
        return self._series.get(key, ())[:index]

    def bars(
        self,
        symbol: str,
        timeframe: Timeframe,
        now: datetime,
        count: int,
    ) -> tuple[Candle, ...]:
        if count < 1:
            raise ValueError("count must be at least 1")
        candles = self._series.get((symbol, timeframe), ())
        index = self._closed_index(symbol, timeframe, now)
        return candles[max(0, index - count) : index]

    def bar(
        self,
        symbol: str,
        timeframe: Timeframe,
        now: datetime,
        offset: int = 0,
    ) -> Candle:
        if offset > 0:
            raise LookAheadError("cannot read a bar that has not closed yet")
        candles = self._series.get((symbol, timeframe), ())
        index = self._closed_index(symbol, timeframe, now) - 1 + offset
        if index < 0 or index >= len(candles):
            raise IndexError("bar is not available")
        return candles[index]


@dataclass(frozen=True, slots=True)
class Context:
    """Everything a strategy may read; all fields are immutable."""

    view: MarketDataView
    symbol: str
    timeframe: Timeframe
    now: datetime
    account: AccountSnapshot
    position: Position | None = None
    symbol_spec: SymbolSpec | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "now", _utc(self.now))

    def bars(self, count: int) -> tuple[Candle, ...]:
        return self.view.bars(self.symbol, self.timeframe, self.now, count)

    def bar(self, offset: int = 0) -> Candle:
        return self.view.bar(self.symbol, self.timeframe, self.now, offset)

    def _visible(self) -> tuple[Candle, ...]:
        return self.view.visible(self.symbol, self.timeframe, self.now)

    def sma(self, period: int) -> Decimal | None:
        return _last(sma([candle.close for candle in self._visible()], period))

    def ema(self, period: int) -> Decimal | None:
        return _last(ema([candle.close for candle in self._visible()], period))

    def atr(self, period: int) -> Decimal | None:
        return _last(atr(self._visible(), period))

    def rsi(self, period: int) -> Decimal | None:
        return _last(rsi([candle.close for candle in self._visible()], period))
