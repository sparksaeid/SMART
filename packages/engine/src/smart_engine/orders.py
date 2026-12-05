"""Immutable order lifecycle with an explicit state trail."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime
from decimal import Decimal
from itertools import pairwise

from smart_core.money import decimal_value

from smart_engine.intents import Open
from smart_engine.types import Order, OrderStatus

_ALLOWED: dict[OrderStatus, frozenset[OrderStatus]] = {
    OrderStatus.INTENT: frozenset({OrderStatus.RISK_CHECKED, OrderStatus.REJECTED}),
    OrderStatus.RISK_CHECKED: frozenset({OrderStatus.SUBMITTED, OrderStatus.REJECTED}),
    OrderStatus.SUBMITTED: frozenset(
        {
            OrderStatus.PARTIALLY_FILLED,
            OrderStatus.FILLED,
            OrderStatus.REJECTED,
            OrderStatus.CANCELED,
        }
    ),
    OrderStatus.PARTIALLY_FILLED: frozenset(
        {
            OrderStatus.PARTIALLY_FILLED,
            OrderStatus.FILLED,
            OrderStatus.CANCELED,
        }
    ),
    OrderStatus.FILLED: frozenset(),
    OrderStatus.REJECTED: frozenset(),
    OrderStatus.CANCELED: frozenset(),
}


def _utc(value: datetime, *, field: str = "at") -> datetime:
    if value.tzinfo is None:
        raise ValueError(f"{field} must be timezone-aware")
    return value.astimezone(UTC)


def _positive(value: Decimal | int | str, field: str) -> Decimal:
    result = decimal_value(value, field=field)
    if result <= 0:
        raise ValueError(f"{field} must be positive")
    return result


@dataclass(frozen=True, slots=True)
class OrderTransition:
    status: OrderStatus
    at: datetime
    reason: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "at", _utc(self.at))


@dataclass(frozen=True, slots=True)
class OrderLifecycle:
    order: Order
    trail: tuple[OrderTransition, ...] = ()

    def __post_init__(self) -> None:
        if not self.trail:
            object.__setattr__(
                self,
                "trail",
                (
                    OrderTransition(
                        status=self.order.status,
                        at=self.order.created_at,
                        reason="created",
                    ),
                ),
            )
        if self.trail[-1].status is not self.order.status:
            raise ValueError("trail tail must match the order status")
        for previous, current in pairwise(self.trail):
            if current.at < previous.at:
                raise ValueError("order transitions must be chronological")

    @property
    def client_order_id(self) -> str:
        return self.order.client_order_id

    @property
    def is_terminal(self) -> bool:
        return self.order.status in {
            OrderStatus.FILLED,
            OrderStatus.REJECTED,
            OrderStatus.CANCELED,
        }

    @classmethod
    def from_intent(
        cls,
        intent: Open,
        *,
        client_order_id: str,
        created_at: datetime,
    ) -> OrderLifecycle:
        if not client_order_id:
            raise ValueError("client_order_id is required")
        order = Order(
            client_order_id=client_order_id,
            symbol=intent.symbol,
            side=intent.side,
            order_type=intent.order_type,
            quantity=intent.quantity,
            created_at=created_at,
            price=intent.price,
            stop_loss=intent.stop_loss,
            take_profit=intent.take_profit,
            status=OrderStatus.INTENT,
        )
        return cls(order=order)

    def transition(
        self,
        status: OrderStatus,
        *,
        at: datetime,
        reason: str | None = None,
        filled_quantity: Decimal | None = None,
        average_fill_price: Decimal | None = None,
    ) -> OrderLifecycle:
        allowed = _ALLOWED[self.order.status]
        if status not in allowed:
            raise ValueError(f"illegal order transition: {self.order.status} -> {status}")

        changed_at = _utc(at)
        if changed_at < self.trail[-1].at:
            raise ValueError("order transition cannot move backwards")

        if status is OrderStatus.PARTIALLY_FILLED:
            if filled_quantity is None or average_fill_price is None:
                raise ValueError("partial fills require quantity and average price")
            filled = _positive(filled_quantity, "filled_quantity")
            if not self.order.filled_quantity < filled < self.order.quantity:
                raise ValueError("partial fill must increase but stay below the quantity")
            updated = replace(
                self.order,
                status=status,
                filled_quantity=filled,
                average_fill_price=_positive(average_fill_price, "average_fill_price"),
            )
        elif status is OrderStatus.FILLED:
            if average_fill_price is None:
                raise ValueError("a filled order requires an average fill price")
            updated = replace(
                self.order,
                status=status,
                filled_quantity=self.order.quantity,
                average_fill_price=_positive(average_fill_price, "average_fill_price"),
            )
        elif status in {OrderStatus.REJECTED, OrderStatus.CANCELED}:
            if not reason:
                raise ValueError("rejected/canceled orders require a reason")
            updated = replace(self.order, status=status)
        else:
            updated = replace(self.order, status=status)
        return replace(
            self,
            order=updated,
            trail=(*self.trail, OrderTransition(status=status, at=changed_at, reason=reason)),
        )
