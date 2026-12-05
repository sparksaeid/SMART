"""Centralized Decimal policy for money, prices and quantities."""

from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Context, Decimal, InvalidOperation, localcontext

DECIMAL_PRECISION = 28
DECIMAL_ROUNDING = ROUND_HALF_EVEN
MONEY_CONTEXT = Context(prec=DECIMAL_PRECISION, rounding=DECIMAL_ROUNDING)
MONEY_QUANTUM = Decimal("0.01")
ZERO = Decimal("0")


def decimal_value(value: Decimal | int | str, *, field: str = "value") -> Decimal:
    """Return a finite Decimal; floats and bools are rejected at the boundary."""
    if isinstance(value, (bool, float)):
        raise TypeError(f"{field} must be a Decimal, int or str; float is not allowed")
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{field} is not a valid decimal") from exc
    if not result.is_finite():
        raise ValueError(f"{field} must be finite")
    return result


def money(value: Decimal | int | str, *, field: str = "money") -> Decimal:
    """Money/price/quantity constructor with the shared context."""
    with localcontext(MONEY_CONTEXT):
        return decimal_value(value, field=field)


def quantize_money(value: Decimal | int | str) -> Decimal:
    with localcontext(MONEY_CONTEXT):
        return money(value).quantize(MONEY_QUANTUM)


def to_minor_units(value: Decimal | int | str) -> int:
    with localcontext(MONEY_CONTEXT):
        return int((money(value) * 100).to_integral_value(rounding=DECIMAL_ROUNDING))


def from_minor_units(value: int) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError("minor units must be an int")
    return money(value) / 100
