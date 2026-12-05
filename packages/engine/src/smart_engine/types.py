"""Immutable engine types; money crosses every boundary as Decimal."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from enum import StrEnum

from smart_core.money import decimal_value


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


class Side(StrEnum):
    BUY = "buy"
    SELL = "sell"


class OrderType(StrEnum):
    MARKET = "market"
    LIMIT = "limit"
    STOP = "stop"


class OrderStatus(StrEnum):
    INTENT = "intent"
    RISK_CHECKED = "risk_checked"
    SUBMITTED = "submitted"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    REJECTED = "rejected"
    CANCELED = "canceled"


def _utc(value: datetime, *, field: str = "timestamp") -> datetime:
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
        object.__setattr__(self, "open_time", _utc(self.open_time, field="open_time"))
        for field in ("open", "high", "low", "close"):
            object.__setattr__(self, field, _positive(getattr(self, field), field))
        if self.spread is not None:
            object.__setattr__(self, "spread", _non_negative(self.spread, field="spread"))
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
    commission_per_lot: Decimal = Decimal("0")
    swap_long: Decimal = Decimal("0")
    swap_short: Decimal = Decimal("0")

    def __post_init__(self) -> None:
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


@dataclass(frozen=True, slots=True)
class Order:
    client_order_id: str
    symbol: str
    side: Side
    order_type: OrderType
    quantity: Decimal
    created_at: datetime
    price: Decimal | None = None
    stop_loss: Decimal | None = None
    take_profit: Decimal | None = None
    status: OrderStatus = OrderStatus.INTENT
    filled_quantity: Decimal = Decimal("0")
    average_fill_price: Decimal | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "quantity", _positive(self.quantity, "quantity"))
        object.__setattr__(self, "created_at", _utc(self.created_at, field="created_at"))
        object.__setattr__(
            self,
            "filled_quantity",
            _non_negative(self.filled_quantity, "filled_quantity"),
        )
        if self.filled_quantity > self.quantity:
            raise ValueError("filled_quantity cannot exceed quantity")
        if self.order_type is not OrderType.MARKET and self.price is None:
            raise ValueError("limit/stop orders require a price")
        if self.price is not None:
            object.__setattr__(self, "price", _positive(self.price, "price"))
        for field in ("stop_loss", "take_profit"):
            value = getattr(self, field)
            if value is not None:
                object.__setattr__(self, field, _positive(value, field))
        if self.average_fill_price is not None:
            object.__setattr__(
                self,
                "average_fill_price",
                _positive(self.average_fill_price, "average_fill_price"),
            )


@dataclass(frozen=True, slots=True)
class Fill:
    order_id: str
    symbol: str
    side: Side
    quantity: Decimal
    price: Decimal
    occurred_at: datetime
    commission: Decimal = Decimal("0")
    swap: Decimal = Decimal("0")
    slippage: Decimal = Decimal("0")

    def __post_init__(self) -> None:
        object.__setattr__(self, "quantity", _positive(self.quantity, "quantity"))
        object.__setattr__(self, "price", _positive(self.price, "price"))
        object.__setattr__(self, "occurred_at", _utc(self.occurred_at, field="occurred_at"))
        object.__setattr__(
            self,
            "commission",
            _non_negative(self.commission, "commission"),
        )
        object.__setattr__(self, "swap", decimal_value(self.swap, field="swap"))
        object.__setattr__(self, "slippage", decimal_value(self.slippage, field="slippage"))


@dataclass(frozen=True, slots=True)
class Position:
    position_id: str
    symbol: str
    side: Side
    quantity: Decimal
    average_price: Decimal
    opened_at: datetime
    stop_loss: Decimal | None = None
    take_profit: Decimal | None = None
    realized_pnl: Decimal = Decimal("0")

    def __post_init__(self) -> None:
        object.__setattr__(self, "quantity", _positive(self.quantity, "quantity"))
        object.__setattr__(
            self,
            "average_price",
            _positive(self.average_price, "average_price"),
        )
        object.__setattr__(self, "opened_at", _utc(self.opened_at, field="opened_at"))
        for field in ("stop_loss", "take_profit"):
            value = getattr(self, field)
            if value is not None:
                object.__setattr__(self, field, _positive(value, field))
        object.__setattr__(
            self, "realized_pnl", decimal_value(self.realized_pnl, field="realized_pnl")
        )


@dataclass(frozen=True, slots=True)
class AccountSnapshot:
    balance: Decimal
    equity: Decimal
    margin_used: Decimal
    free_margin: Decimal
    floating_pnl: Decimal
    as_of: datetime
    currency: str = "USD"

    def __post_init__(self) -> None:
        for field in ("balance", "equity", "margin_used", "free_margin", "floating_pnl"):
            object.__setattr__(self, field, decimal_value(getattr(self, field), field=field))
        object.__setattr__(self, "as_of", _utc(self.as_of, field="as_of"))
        if self.margin_used < 0 or self.free_margin < 0:
            raise ValueError("margin values must not be negative")
