"""Immutable provider-facing market data types."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from enum import StrEnum

from smart_core.money import ZERO, decimal_value


class Timeframe(StrEnum):
    M1 = "M1"
    M5 = "M5"
    M15 = "M15"
    M30 = "M30"
    H1 = "H1"
    H4 = "H4"
    D1 = "D1"
    W1 = "W1"

    @property
    def duration(self) -> timedelta:
        return {
            Timeframe.M1: timedelta(minutes=1),
            Timeframe.M5: timedelta(minutes=5),
            Timeframe.M15: timedelta(minutes=15),
            Timeframe.M30: timedelta(minutes=30),
            Timeframe.H1: timedelta(hours=1),
            Timeframe.H4: timedelta(hours=4),
            Timeframe.D1: timedelta(days=1),
            Timeframe.W1: timedelta(weeks=1),
        }[self]


def _utc(value: datetime, *, field: str) -> datetime:
    if value.tzinfo is None:
        raise ValueError(f"{field} must be timezone-aware")
    return value.astimezone(UTC)


def _positive(value: Decimal | int | str, field: str) -> Decimal:
    result = decimal_value(value, field=field)
    if result <= 0:
        raise ValueError(f"{field} must be positive")
    return result


def _non_negative(value: Decimal | int | str, field: str) -> Decimal:
    result = decimal_value(value, field=field)
    if result < 0:
        raise ValueError(f"{field} must not be negative")
    return result


def _symbol(value: str) -> str:
    symbol = value.strip().upper()
    if not symbol:
        raise ValueError("symbol is required")
    return symbol


@dataclass(frozen=True, slots=True)
class Candle:
    symbol: str
    timeframe: Timeframe
    open_time: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    tick_volume: int = 0
    spread: Decimal | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "symbol", _symbol(self.symbol))
        object.__setattr__(self, "open_time", _utc(self.open_time, field="open_time"))
        for field in ("open", "high", "low", "close"):
            object.__setattr__(self, field, _positive(getattr(self, field), field))
        if self.spread is not None:
            object.__setattr__(self, "spread", _non_negative(self.spread, "spread"))
        if self.tick_volume < 0:
            raise ValueError("tick_volume must not be negative")
        if self.high < max(self.open, self.close, self.low):
            raise ValueError("high must not be below open/close/low")
        if self.low > min(self.open, self.close, self.high):
            raise ValueError("low must not be above open/close/high")

    @property
    def close_time(self) -> datetime:
        return self.open_time + self.timeframe.duration


@dataclass(frozen=True, slots=True)
class Quote:
    symbol: str
    bid: Decimal
    ask: Decimal
    time: datetime

    def __post_init__(self) -> None:
        object.__setattr__(self, "symbol", _symbol(self.symbol))
        object.__setattr__(self, "bid", _positive(self.bid, "bid"))
        object.__setattr__(self, "ask", _positive(self.ask, "ask"))
        object.__setattr__(self, "time", _utc(self.time, field="time"))
        if self.ask < self.bid:
            raise ValueError("ask must not be below bid")

    @property
    def spread(self) -> Decimal:
        return self.ask - self.bid

    @property
    def mid(self) -> Decimal:
        return (self.bid + self.ask) / 2


@dataclass(frozen=True, slots=True)
class SymbolSpec:
    symbol: str
    digits: int
    point: Decimal
    contract_size: Decimal
    min_lot: Decimal
    max_lot: Decimal
    lot_step: Decimal
    margin_rate: Decimal
    currency: str = "USD"
    commission_per_lot: Decimal = ZERO
    swap_long: Decimal = ZERO
    swap_short: Decimal = ZERO

    def __post_init__(self) -> None:
        object.__setattr__(self, "symbol", _symbol(self.symbol))
        if not 0 <= self.digits <= 10:
            raise ValueError("digits must be between 0 and 10")
        object.__setattr__(self, "point", _positive(self.point, "point"))
        object.__setattr__(self, "contract_size", _positive(self.contract_size, "contract_size"))
        object.__setattr__(self, "min_lot", _positive(self.min_lot, "min_lot"))
        object.__setattr__(self, "max_lot", _positive(self.max_lot, "max_lot"))
        object.__setattr__(self, "lot_step", _positive(self.lot_step, "lot_step"))
        object.__setattr__(self, "margin_rate", _positive(self.margin_rate, "margin_rate"))
        object.__setattr__(
            self,
            "commission_per_lot",
            _non_negative(self.commission_per_lot, "commission_per_lot"),
        )
        object.__setattr__(self, "swap_long", decimal_value(self.swap_long, field="swap_long"))
        object.__setattr__(self, "swap_short", decimal_value(self.swap_short, field="swap_short"))
        if self.max_lot < self.min_lot:
            raise ValueError("max_lot must be at least min_lot")
        if self.margin_rate > 1:
            raise ValueError("margin_rate must be at most 1")
        if len(self.currency) != 3:
            raise ValueError("currency must be a 3-letter code")
