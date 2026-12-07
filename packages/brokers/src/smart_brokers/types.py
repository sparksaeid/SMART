"""Immutable gateway-facing account, position and deal types."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum

from smart_core.money import ZERO, decimal_value


class AccessLevel(StrEnum):
    MONITOR = "monitor"
    TRADE = "trade"


class BrokerSide(StrEnum):
    BUY = "buy"
    SELL = "sell"


class DealEntry(StrEnum):
    IN = "in"
    OUT = "out"
    INOUT = "inout"


class DealSource(StrEnum):
    SMART = "smart"
    MANUAL = "manual"
    UNKNOWN = "unknown"


def _text(value: str, *, field: str) -> str:
    result = value.strip()
    if not result:
        raise ValueError(f"{field} is required")
    return result


def _symbol(value: str) -> str:
    return _text(value, field="symbol").upper()


def _utc(value: datetime, *, field: str) -> datetime:
    if value.tzinfo is None:
        raise ValueError(f"{field} must be timezone-aware")
    return value.astimezone(UTC)


def _decimal(value: Decimal | int | str, *, field: str) -> Decimal:
    return decimal_value(value, field=field)


def _positive(value: Decimal | int | str, *, field: str) -> Decimal:
    result = _decimal(value, field=field)
    if result <= 0:
        raise ValueError(f"{field} must be positive")
    return result


def _non_negative(value: Decimal | int | str, *, field: str) -> Decimal:
    result = _decimal(value, field=field)
    if result < 0:
        raise ValueError(f"{field} must not be negative")
    return result


@dataclass(frozen=True, slots=True)
class BrokerAccountInfo:
    login: int
    server: str
    currency: str
    balance: Decimal
    equity: Decimal
    margin_used: Decimal
    free_margin: Decimal
    leverage: int
    trade_allowed: bool
    as_of: datetime

    def __post_init__(self) -> None:
        if isinstance(self.login, bool) or not isinstance(self.login, int) or self.login <= 0:
            raise ValueError("login must be a positive integer")
        object.__setattr__(self, "server", _text(self.server, field="server"))
        object.__setattr__(self, "currency", _text(self.currency, field="currency").upper())
        if len(self.currency) != 3:
            raise ValueError("currency must be a 3-letter code")
        object.__setattr__(self, "balance", _decimal(self.balance, field="balance"))
        object.__setattr__(self, "equity", _decimal(self.equity, field="equity"))
        object.__setattr__(
            self, "margin_used", _non_negative(self.margin_used, field="margin_used")
        )
        object.__setattr__(self, "free_margin", _decimal(self.free_margin, field="free_margin"))
        if isinstance(self.leverage, bool) or not isinstance(self.leverage, int):
            raise ValueError("leverage must be an integer")
        if self.leverage <= 0:
            raise ValueError("leverage must be positive")
        object.__setattr__(self, "as_of", _utc(self.as_of, field="as_of"))


@dataclass(frozen=True, slots=True)
class BrokerPosition:
    position_id: str
    symbol: str
    side: BrokerSide
    volume: Decimal
    open_price: Decimal
    current_price: Decimal
    floating_pnl: Decimal
    opened_at: datetime
    stop_loss: Decimal | None = None
    take_profit: Decimal | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "position_id", _text(self.position_id, field="position_id"))
        object.__setattr__(self, "symbol", _symbol(self.symbol))
        object.__setattr__(self, "volume", _positive(self.volume, field="volume"))
        object.__setattr__(self, "open_price", _positive(self.open_price, field="open_price"))
        object.__setattr__(
            self, "current_price", _positive(self.current_price, field="current_price")
        )
        object.__setattr__(self, "floating_pnl", _decimal(self.floating_pnl, field="floating_pnl"))
        object.__setattr__(self, "opened_at", _utc(self.opened_at, field="opened_at"))
        for field in ("stop_loss", "take_profit"):
            value = getattr(self, field)
            if value is not None:
                object.__setattr__(self, field, _positive(value, field=field))


@dataclass(frozen=True, slots=True)
class BrokerDeal:
    deal_id: str
    position_id: str
    symbol: str
    side: BrokerSide
    entry: DealEntry
    volume: Decimal
    price: Decimal
    profit: Decimal
    closed_at: datetime
    commission: Decimal = ZERO
    swap: Decimal = ZERO
    source: DealSource = DealSource.UNKNOWN

    def __post_init__(self) -> None:
        object.__setattr__(self, "deal_id", _text(self.deal_id, field="deal_id"))
        object.__setattr__(self, "position_id", _text(self.position_id, field="position_id"))
        object.__setattr__(self, "symbol", _symbol(self.symbol))
        object.__setattr__(self, "volume", _positive(self.volume, field="volume"))
        object.__setattr__(self, "price", _positive(self.price, field="price"))
        object.__setattr__(self, "profit", _decimal(self.profit, field="profit"))
        object.__setattr__(self, "closed_at", _utc(self.closed_at, field="closed_at"))
        object.__setattr__(self, "commission", _decimal(self.commission, field="commission"))
        object.__setattr__(self, "swap", _decimal(self.swap, field="swap"))


@dataclass(frozen=True, slots=True)
class OrderRequest:
    symbol: str
    side: BrokerSide
    volume: Decimal
    stop_loss: Decimal | None = None
    take_profit: Decimal | None = None
    comment: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "symbol", _symbol(self.symbol))
        object.__setattr__(self, "volume", _positive(self.volume, field="volume"))
        for field in ("stop_loss", "take_profit"):
            value = getattr(self, field)
            if value is not None:
                object.__setattr__(self, field, _positive(value, field=field))
        object.__setattr__(self, "comment", self.comment.strip())


@dataclass(frozen=True, slots=True)
class OrderReceipt:
    order_id: str
    position_id: str
    price: Decimal
    volume: Decimal
    retcode: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "order_id", _text(self.order_id, field="order_id"))
        object.__setattr__(self, "position_id", _text(self.position_id, field="position_id"))
        object.__setattr__(self, "price", _positive(self.price, field="price"))
        object.__setattr__(self, "volume", _positive(self.volume, field="volume"))
        if isinstance(self.retcode, bool) or not isinstance(self.retcode, int):
            raise ValueError("retcode must be an integer")
