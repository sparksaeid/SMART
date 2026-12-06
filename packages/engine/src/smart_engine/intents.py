"""Strategy intents; the engine turns them into checked orders."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from smart_core.money import decimal_value

from smart_engine.types import OrderType, Side


def _positive(value: Decimal | int | str, field: str) -> Decimal:
    result = decimal_value(value, field=field)
    if result <= 0:
        raise ValueError(f"{field} must be positive")
    return result


@dataclass(frozen=True, slots=True)
class Open:
    symbol: str
    side: Side
    quantity: Decimal
    order_type: OrderType = OrderType.MARKET
    price: Decimal | None = None
    stop_loss: Decimal | None = None
    take_profit: Decimal | None = None
    comment: str | None = None

    def __post_init__(self) -> None:
        if not self.symbol:
            raise ValueError("symbol is required")
        object.__setattr__(self, "quantity", _positive(self.quantity, "quantity"))
        if self.order_type is not OrderType.MARKET and self.price is None:
            raise ValueError("limit/stop intents require a price")
        if self.price is not None:
            object.__setattr__(self, "price", _positive(self.price, "price"))
        for field in ("stop_loss", "take_profit"):
            value = getattr(self, field)
            if value is not None:
                object.__setattr__(self, field, _positive(value, field))


@dataclass(frozen=True, slots=True)
class Modify:
    order_id: str
    stop_loss: Decimal | None = None
    take_profit: Decimal | None = None
    price: Decimal | None = None

    def __post_init__(self) -> None:
        if not self.order_id:
            raise ValueError("order_id is required")
        if self.stop_loss is None and self.take_profit is None and self.price is None:
            raise ValueError("modify requires at least one change")
        for field in ("stop_loss", "take_profit", "price"):
            value = getattr(self, field)
            if value is not None:
                object.__setattr__(self, field, _positive(value, field))


@dataclass(frozen=True, slots=True)
class ModifyPosition:
    """Change the protective stop and/or target of an open position."""

    position_id: str
    stop_loss: Decimal | None = None
    take_profit: Decimal | None = None

    def __post_init__(self) -> None:
        if not self.position_id:
            raise ValueError("position_id is required")
        if self.stop_loss is None and self.take_profit is None:
            raise ValueError("modify_position requires a stop_loss or take_profit")
        for field in ("stop_loss", "take_profit"):
            value = getattr(self, field)
            if value is not None:
                object.__setattr__(self, field, _positive(value, field))


@dataclass(frozen=True, slots=True)
class Close:
    position_id: str
    quantity: Decimal | None = None

    def __post_init__(self) -> None:
        if not self.position_id:
            raise ValueError("position_id is required")
        if self.quantity is not None:
            object.__setattr__(self, "quantity", _positive(self.quantity, "quantity"))


@dataclass(frozen=True, slots=True)
class Nothing:
    """No action for this decision."""


type Intent = Open | Modify | ModifyPosition | Close | Nothing
