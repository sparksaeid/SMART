"""Reconstruct closed trades and a dense equity curve from simulator events."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, cast

from smart_engine.events import EventType
from smart_engine.metrics import EquityPoint, Trade, compute_metrics
from smart_engine.simulator import SimulationResult
from smart_engine.types import Candle, Side, SymbolSpec


class ExtractionError(RuntimeError):
    """The event stream cannot be reconciled with the final account snapshot."""


@dataclass(frozen=True, slots=True)
class _Position:
    side: Side
    quantity: Decimal
    average: Decimal


def extract_trades(result: SimulationResult, spec: SymbolSpec) -> list[Trade]:
    statuses: dict[str, str] = {}
    entry: tuple[Mapping[str, Any], datetime] | None = None
    trades: list[Trade] = []
    for event in result.events:
        payload = event.payload
        if event.event_type is EventType.ORDER:
            statuses[str(payload["client_order_id"])] = str(payload["status"])
        elif event.event_type is EventType.FILL:
            status = statuses.get(str(payload["order_id"]), "")
            if status == "filled" and entry is None:
                entry = (payload, event.occurred_at)
            elif status.startswith("exit_") and entry is not None:
                trades.append(_trade(entry[0], entry[1], payload, event.occurred_at, spec))
                entry = None
    return trades


def build_equity(
    result: SimulationResult,
    candles: Sequence[Candle],
    initial_balance: Decimal | int | str,
    spec: SymbolSpec,
) -> list[EquityPoint]:
    if not candles:
        raise ExtractionError("equity requires at least one candle")
    fills = [
        (event.occurred_at, event.payload)
        for event in result.events
        if event.event_type is EventType.FILL
    ]
    balance = Decimal(str(initial_balance))
    position: _Position | None = None
    points: list[EquityPoint] = []
    index = 0
    for candle in candles:
        while index < len(fills) and fills[index][0] <= candle.close_time:
            balance = Decimal(str(fills[index][1]["balance"]))
            position = _apply_fill(position, fills[index][1])
            index += 1
        point = EquityPoint(
            candle.close_time,
            _mark(balance, position, candle.close, spec),
        )
        if points and points[-1].time == point.time:
            points[-1] = point
        else:
            points.append(point)
    if points[-1].equity != result.final.equity:
        raise ExtractionError(
            f"reconstructed equity {points[-1].equity} "
            f"does not match final equity {result.final.equity}"
        )
    return points


def compute_summary(
    result: SimulationResult,
    trades: list[Trade],
    equity: list[EquityPoint],
    initial_balance: Decimal,
    *,
    symbol: str,
    timeframe: str,
    bars: int,
) -> dict[str, Any]:
    metrics = compute_metrics(trades, equity, initial_balance)
    summary = cast(dict[str, Any], _jsonable(asdict(metrics)))
    summary.update(
        {
            "final_balance": _money(result.final.balance),
            "symbol": symbol,
            "timeframe": timeframe,
            "bars": bars,
        }
    )
    return summary


def _trade(
    entry_payload: Mapping[str, Any],
    entry_time: datetime,
    exit_payload: Mapping[str, Any],
    exit_time: datetime,
    spec: SymbolSpec,
) -> Trade:
    side = Side(str(entry_payload["side"]))
    quantity = Decimal(str(entry_payload["quantity"]))
    entry_price = Decimal(str(entry_payload["price"]))
    exit_price = Decimal(str(exit_payload["price"]))
    quantum = Decimal(1).scaleb(-spec.digits)
    direction = Decimal(1) if side is Side.BUY else Decimal(-1)
    gross = (exit_price - entry_price) * quantity * spec.contract_size * direction
    costs = (
        Decimal(str(entry_payload.get("commission", 0)))
        + Decimal(str(entry_payload.get("swap", 0)))
        + Decimal(str(exit_payload.get("commission", 0)))
        + Decimal(str(exit_payload.get("swap", 0)))
    )
    return Trade(
        side=side,
        entry_time=entry_time,
        exit_time=exit_time,
        pnl=(gross - costs).quantize(Decimal("0.00001")),
        # shortcut: entry stop-loss is not in ORDER events yet; R buckets stay empty.
        r_multiple=None,
        symbol=str(entry_payload["symbol"]),
        entry_price=entry_price.quantize(quantum),
        exit_price=exit_price.quantize(quantum),
    )


def _apply_fill(
    position: _Position | None,
    payload: Mapping[str, Any],
) -> _Position | None:
    side = Side(str(payload["side"]))
    quantity = Decimal(str(payload["quantity"]))
    price = Decimal(str(payload["price"]))
    if position is None:
        return _Position(side, quantity, price)
    if position.side is side:
        total = position.quantity + quantity
        average = (position.average * position.quantity + price * quantity) / total
        return _Position(side, total, average)
    closed = min(position.quantity, quantity)
    remaining = position.quantity - closed
    if quantity > closed:
        return _Position(side, quantity - closed, price)
    if remaining == 0:
        return None
    return _Position(position.side, remaining, position.average)


def _mark(
    balance: Decimal,
    position: _Position | None,
    price: Decimal,
    spec: SymbolSpec,
) -> Decimal:
    if position is None:
        return balance
    direction = Decimal(1) if position.side is Side.BUY else Decimal(-1)
    floating = (price - position.average) * position.quantity * spec.contract_size * direction
    return balance + floating


def _money(value: Decimal) -> str:
    return f"{value:.5f}"


def _jsonable(value: Any) -> Any:
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    return value
