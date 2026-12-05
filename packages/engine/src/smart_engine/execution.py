"""Execution port and deterministic simulated execution adapter."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from smart_core.money import ZERO

from smart_engine.fill import market_fill, resting_fill
from smart_engine.types import Candle, Fill, Order, OrderStatus, OrderType, SymbolSpec


@dataclass(frozen=True, slots=True)
class Rejected:
    reason: str


@dataclass(frozen=True, slots=True)
class Unknown:
    reason: str


type ExecutionResult = Fill | Rejected | Unknown

_EXECUTABLE = frozenset(
    {OrderStatus.RISK_CHECKED, OrderStatus.SUBMITTED, OrderStatus.PARTIALLY_FILLED}
)


class ExecutionModel(Protocol):
    def execute(
        self,
        order: Order,
        candle: Candle,
        *,
        spread: Decimal = ZERO,
        slippage: Decimal = ZERO,
    ) -> ExecutionResult: ...


class SimulatedExecution:
    def __init__(self, spec: SymbolSpec) -> None:
        self.spec = spec

    def execute(
        self,
        order: Order,
        candle: Candle,
        *,
        spread: Decimal = ZERO,
        slippage: Decimal = ZERO,
    ) -> ExecutionResult:
        if order.status not in _EXECUTABLE:
            return Rejected("order is not executable in its current state")
        try:
            if order.order_type is OrderType.MARKET:
                return market_fill(
                    order,
                    candle,
                    self.spec,
                    spread=spread,
                    slippage=slippage,
                )
            fill = resting_fill(order, candle, self.spec)
            if fill is None:
                return Rejected("limit/stop price was not touched")
            return fill
        except ValueError as exc:
            return Rejected(str(exc))
