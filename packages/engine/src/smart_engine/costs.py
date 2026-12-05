"""Spread, commission, swap and slippage cost math in account currency."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from smart_core.money import ZERO, decimal_value

from smart_engine.types import Side, SymbolSpec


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
class CostBreakdown:
    spread: Decimal
    commission: Decimal
    swap: Decimal
    slippage: Decimal

    @property
    def total(self) -> Decimal:
        return self.spread + self.commission + self.swap + self.slippage

    def net_pnl(self, gross_pnl: Decimal | int | str) -> Decimal:
        return decimal_value(gross_pnl, field="gross_pnl") - self.total


class CostModel:
    """Stateless cost model; never mutates the portfolio."""

    def costs(
        self,
        spec: SymbolSpec,
        side: Side,
        quantity: Decimal | int | str,
        *,
        spread: Decimal | int | str = ZERO,
        slippage: Decimal | int | str = ZERO,
        nights: int = 0,
    ) -> CostBreakdown:
        lots = _positive(quantity, "quantity")
        spread_value = _non_negative(spread, "spread")
        slippage_value = _non_negative(slippage, "slippage")
        if isinstance(nights, bool) or not isinstance(nights, int):
            raise TypeError("nights must be an integer")
        if nights < 0:
            raise ValueError("nights must not be negative")

        swap_rate = spec.swap_long if side is Side.BUY else spec.swap_short
        return CostBreakdown(
            spread=spread_value * spec.contract_size * lots,
            commission=spec.commission_per_lot * lots,
            swap=swap_rate * lots * nights,
            slippage=slippage_value * spec.contract_size * lots,
        )

    def gross_pnl(
        self,
        spec: SymbolSpec,
        side: Side,
        entry_price: Decimal | int | str,
        exit_price: Decimal | int | str,
        quantity: Decimal | int | str,
    ) -> Decimal:
        entry = _positive(entry_price, "entry_price")
        exit_value = _positive(exit_price, "exit_price")
        lots = _positive(quantity, "quantity")
        direction = Decimal(1) if side is Side.BUY else Decimal(-1)
        return (exit_value - entry) * spec.contract_size * lots * direction

    def net_pnl(
        self,
        spec: SymbolSpec,
        side: Side,
        entry_price: Decimal | int | str,
        exit_price: Decimal | int | str,
        quantity: Decimal | int | str,
        *,
        spread: Decimal | int | str = ZERO,
        slippage: Decimal | int | str = ZERO,
        nights: int = 0,
    ) -> Decimal:
        gross = self.gross_pnl(spec, side, entry_price, exit_price, quantity)
        costs = self.costs(
            spec,
            side,
            quantity,
            spread=spread,
            slippage=slippage,
            nights=nights,
        )
        return costs.net_pnl(gross)
