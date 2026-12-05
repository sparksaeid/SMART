"""Risk sizing, lot-step rounding and margin checks."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_FLOOR, Decimal, localcontext
from typing import Literal

from smart_core.money import MONEY_CONTEXT, decimal_value

from smart_engine.types import SymbolSpec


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
class SizingResult:
    lots: Decimal | None
    reason: Literal["ok", "below_min_lot", "insufficient_margin"]
    margin: Decimal | None = None


def round_lot_down(quantity: Decimal | int | str, spec: SymbolSpec) -> Decimal | None:
    """Round down to the broker lot step; returns None below the minimum."""
    lots = decimal_value(quantity, field="quantity")
    if lots < 0:
        raise ValueError("quantity must not be negative")
    if lots < spec.min_lot:
        return None
    with localcontext(MONEY_CONTEXT):
        steps = (lots / spec.lot_step).to_integral_value(rounding=ROUND_FLOOR)
        rounded = min(steps * spec.lot_step, spec.max_lot)
    return rounded if rounded >= spec.min_lot else None


def margin_required(
    spec: SymbolSpec,
    lots: Decimal | int | str,
    price: Decimal | int | str,
) -> Decimal:
    quantity = _positive(lots, "lots")
    price_value = _positive(price, "price")
    with localcontext(MONEY_CONTEXT):
        return quantity * spec.contract_size * price_value * spec.margin_rate


def size_position(
    spec: SymbolSpec,
    *,
    equity: Decimal | int | str,
    free_margin: Decimal | int | str,
    risk_percent: Decimal | int | str,
    stop_distance: Decimal | int | str,
    price: Decimal | int | str,
) -> SizingResult:
    equity_value = _non_negative(equity, "equity")
    free_margin_value = _non_negative(free_margin, "free_margin")
    risk_value = _positive(risk_percent, "risk_percent")
    stop_value = _positive(stop_distance, "stop_distance")
    price_value = _positive(price, "price")
    if risk_value > 100:
        raise ValueError("risk_percent must be at most 100")

    with localcontext(MONEY_CONTEXT):
        risk_amount = equity_value * risk_value / Decimal(100)
        risk_per_lot = stop_value * spec.contract_size
        raw_lots = risk_amount / risk_per_lot
        lots = round_lot_down(raw_lots, spec)
        if lots is None:
            return SizingResult(None, "below_min_lot")
        margin = margin_required(spec, lots, price_value)
        if margin > free_margin_value:
            return SizingResult(None, "insufficient_margin", margin)
    return SizingResult(lots, "ok", margin)
