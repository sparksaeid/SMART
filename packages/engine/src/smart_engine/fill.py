"""Deterministic bar-close, resting-order and intrabar exit fill rules."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Literal

from smart_core.money import ZERO, decimal_value

from smart_engine.types import Candle, Fill, Order, OrderType, Position, Side, SymbolSpec


@dataclass(frozen=True, slots=True)
class PositionExit:
    position_id: str
    price: Decimal
    reason: Literal["stop_loss", "take_profit"]
    at: datetime


def _remaining(order: Order, candle: Candle, spec: SymbolSpec) -> Decimal:
    if order.symbol != candle.symbol or order.symbol != spec.symbol:
        raise ValueError("order, candle and symbol spec must share a symbol")
    remaining = order.quantity - order.filled_quantity
    if remaining <= 0:
        raise ValueError("order has no remaining quantity")
    return remaining


def _commission(spec: SymbolSpec, quantity: Decimal) -> Decimal:
    return spec.commission_per_lot * quantity


def market_fill(
    order: Order,
    candle: Candle,
    spec: SymbolSpec,
    *,
    spread: Decimal = ZERO,
    slippage: Decimal = ZERO,
    at: datetime | None = None,
) -> Fill:
    """Fill a market order at the closed bar's close, adjusted for costs."""
    quantity = _remaining(order, candle, spec)
    spread_value = decimal_value(spread, field="spread")
    slippage_value = decimal_value(slippage, field="slippage")
    if spread_value < 0 or slippage_value < 0:
        raise ValueError("spread and slippage must not be negative")

    half_spread = spread_value / 2
    if order.side is Side.BUY:
        price = candle.close + half_spread + slippage_value
        signed_slippage = slippage_value
    else:
        price = candle.close - half_spread - slippage_value
        signed_slippage = -slippage_value
    if price <= 0:
        raise ValueError("fill price must be positive")

    return Fill(
        order_id=order.client_order_id,
        symbol=order.symbol,
        side=order.side,
        quantity=quantity,
        price=price,
        occurred_at=at or candle.close_time,
        commission=_commission(spec, quantity),
        slippage=signed_slippage,
    )


def resting_fill(
    order: Order,
    candle: Candle,
    spec: SymbolSpec,
    *,
    at: datetime | None = None,
) -> Fill | None:
    """Fill a touched limit/stop order at the limit/stop or a gapped better/worse price."""
    if order.order_type is OrderType.MARKET:
        raise ValueError("resting_fill does not accept market orders")
    if order.price is None:
        raise ValueError("limit/stop orders require a price")
    quantity = _remaining(order, candle, spec)
    limit = order.price
    price: Decimal | None = None

    if order.order_type is OrderType.LIMIT:
        if order.side is Side.BUY and candle.low <= limit:
            price = min(candle.open, limit)
        elif order.side is Side.SELL and candle.high >= limit:
            price = max(candle.open, limit)
    else:
        if order.side is Side.BUY and candle.high >= limit:
            price = max(candle.open, limit)
        elif order.side is Side.SELL and candle.low <= limit:
            price = min(candle.open, limit)

    if price is None:
        return None
    return Fill(
        order_id=order.client_order_id,
        symbol=order.symbol,
        side=order.side,
        quantity=quantity,
        price=price,
        occurred_at=at or candle.close_time,
        commission=_commission(spec, quantity),
    )


def resolve_position_exit(position: Position, candle: Candle) -> PositionExit | None:
    """Resolve SL/TP inside a bar; when both touch, SL wins (conservative)."""
    if position.symbol != candle.symbol:
        raise ValueError("position and candle must share a symbol")
    stop_loss = position.stop_loss
    take_profit = position.take_profit

    if position.side is Side.BUY:
        if stop_loss is not None and candle.low <= stop_loss:
            price = candle.open if candle.open <= stop_loss else stop_loss
            return PositionExit(position.position_id, price, "stop_loss", candle.close_time)
        if take_profit is not None and candle.high >= take_profit:
            price = candle.open if candle.open >= take_profit else take_profit
            return PositionExit(position.position_id, price, "take_profit", candle.close_time)
    else:
        if stop_loss is not None and candle.high >= stop_loss:
            price = candle.open if candle.open >= stop_loss else stop_loss
            return PositionExit(position.position_id, price, "stop_loss", candle.close_time)
        if take_profit is not None and candle.low <= take_profit:
            price = candle.open if candle.open <= take_profit else take_profit
            return PositionExit(position.position_id, price, "take_profit", candle.close_time)
    return None
