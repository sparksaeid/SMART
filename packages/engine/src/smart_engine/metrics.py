"""Backtest performance metrics with documented formulas and rounding."""

from __future__ import annotations

import math
import statistics
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from itertools import pairwise

from smart_core.money import ZERO, decimal_value

from smart_engine.types import Side

_DECIMALS = Decimal("0.0001")
_DAYS = 252


@dataclass(frozen=True, slots=True)
class Trade:
    side: Side
    entry_time: datetime
    exit_time: datetime
    pnl: Decimal
    r_multiple: Decimal | None = None
    symbol: str = ""
    entry_price: Decimal | None = None
    exit_price: Decimal | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "entry_time", _utc(self.entry_time, "entry_time"))
        object.__setattr__(self, "exit_time", _utc(self.exit_time, "exit_time"))
        if self.exit_time < self.entry_time:
            raise ValueError("exit_time is before entry_time")
        object.__setattr__(self, "pnl", decimal_value(self.pnl, field="pnl"))
        if self.r_multiple is not None:
            object.__setattr__(
                self,
                "r_multiple",
                decimal_value(self.r_multiple, field="r_multiple"),
            )
        if self.entry_price is not None:
            object.__setattr__(
                self,
                "entry_price",
                decimal_value(self.entry_price, field="entry_price"),
            )
        if self.exit_price is not None:
            object.__setattr__(
                self,
                "exit_price",
                decimal_value(self.exit_price, field="exit_price"),
            )


@dataclass(frozen=True, slots=True)
class EquityPoint:
    time: datetime
    equity: Decimal

    def __post_init__(self) -> None:
        object.__setattr__(self, "time", _utc(self.time, "time"))
        object.__setattr__(self, "equity", decimal_value(self.equity, field="equity"))


@dataclass(frozen=True, slots=True)
class Breakdown:
    trades: int
    wins: int
    net_pnl: Decimal
    win_rate: Decimal


@dataclass(frozen=True, slots=True)
class Metrics:
    initial_balance: Decimal
    final_equity: Decimal
    net_profit: Decimal
    return_pct: Decimal
    max_drawdown: Decimal
    max_drawdown_pct: Decimal
    sharpe: Decimal
    sortino: Decimal
    profit_factor: Decimal | None
    expectancy: Decimal
    win_rate: Decimal
    avg_win: Decimal
    avg_loss: Decimal
    trade_count: int
    avg_holding_minutes: Decimal
    exposure: Decimal
    monthly: dict[str, Decimal]
    r_distribution: dict[str, int]
    long: Breakdown
    short: Breakdown
    weekdays: dict[str, Breakdown]
    sessions: dict[str, Breakdown]


def compute_metrics(
    trades: list[Trade],
    equity: list[EquityPoint],
    initial_balance: Decimal | int | str,
) -> Metrics:
    initial = decimal_value(initial_balance, field="initial_balance")
    if initial <= 0:
        raise ValueError("initial_balance must be positive")
    final = equity[-1].equity if equity else initial
    net = final - initial
    wins = [trade for trade in trades if trade.pnl > 0]
    losses = [trade for trade in trades if trade.pnl < 0]
    gross_win = sum((trade.pnl for trade in wins), ZERO)
    gross_loss = abs(sum((trade.pnl for trade in losses), ZERO))
    profit_factor = gross_win / gross_loss if gross_loss > 0 else None
    count = len(trades)

    sharpe, sortino = _risk_adjusted(equity)
    max_drawdown, max_drawdown_pct = _drawdown(equity, initial)
    holding = [((trade.exit_time - trade.entry_time).total_seconds() / 60) for trade in trades]
    exposure = _exposure(trades, equity)

    by_month: dict[str, Decimal] = {}
    for trade in trades:
        key = trade.exit_time.strftime("%Y-%m")
        by_month[key] = by_month.get(key, ZERO) + trade.pnl

    return Metrics(
        initial_balance=_q(initial),
        final_equity=_q(final),
        net_profit=_q(net),
        return_pct=_pct(net / initial),
        max_drawdown=_q(max_drawdown),
        max_drawdown_pct=_q(max_drawdown_pct),
        sharpe=_q(sharpe),
        sortino=_q(sortino),
        profit_factor=None if profit_factor is None else _q(profit_factor),
        expectancy=_q(net / count) if count else ZERO,
        win_rate=_pct(len(wins) / count) if count else ZERO,
        avg_win=_q(gross_win / len(wins)) if wins else ZERO,
        avg_loss=_q(-gross_loss / len(losses)) if losses else ZERO,
        trade_count=count,
        avg_holding_minutes=_q(sum(holding) / count) if count else ZERO,
        exposure=_q(exposure),
        monthly={key: _q(value) for key, value in sorted(by_month.items())},
        r_distribution=_r_distribution(trades),
        long=_breakdown([trade for trade in trades if trade.side is Side.BUY]),
        short=_breakdown([trade for trade in trades if trade.side is Side.SELL]),
        weekdays=_group(trades, lambda trade: trade.entry_time.strftime("%A")),
        sessions=_group(trades, lambda trade: _session(trade.entry_time.hour)),
    )


def _breakdown(trades: list[Trade]) -> Breakdown:
    wins = sum(1 for trade in trades if trade.pnl > 0)
    count = len(trades)
    return Breakdown(
        trades=count,
        wins=wins,
        net_pnl=_q(sum((trade.pnl for trade in trades), ZERO)),
        win_rate=_pct(wins / count) if count else ZERO,
    )


def _group(trades: list[Trade], key: Callable[[Trade], str]) -> dict[str, Breakdown]:
    groups: dict[str, list[Trade]] = {}
    for trade in trades:
        name = key(trade)
        groups.setdefault(str(name), []).append(trade)
    return {name: _breakdown(group) for name, group in sorted(groups.items())}


def _session(hour: int) -> str:
    if hour < 8:
        return "asia"
    if hour < 13:
        return "london"
    if hour < 21:
        return "new_york"
    return "late"


def _r_distribution(trades: list[Trade]) -> dict[str, int]:
    buckets = {
        "<-2": 0,
        "-2..-1": 0,
        "-1..0": 0,
        "0..1": 0,
        "1..2": 0,
        "2..3": 0,
        ">3": 0,
    }
    for trade in trades:
        if trade.r_multiple is None:
            continue
        value = trade.r_multiple
        if value < -2:
            buckets["<-2"] += 1
        elif value < -1:
            buckets["-2..-1"] += 1
        elif value < 0:
            buckets["-1..0"] += 1
        elif value < 1:
            buckets["0..1"] += 1
        elif value < 2:
            buckets["1..2"] += 1
        elif value <= 3:
            buckets["2..3"] += 1
        else:
            buckets[">3"] += 1
    return buckets


def _drawdown(equity: list[EquityPoint], initial: Decimal) -> tuple[float, float]:
    peak = initial
    max_abs = 0.0
    max_pct = 0.0
    for point in equity:
        peak = max(peak, point.equity)
        drop = float(peak - point.equity)
        if drop > max_abs:
            max_abs = drop
            max_pct = drop / float(peak) * 100 if peak > 0 else 0.0
    return max_abs, max_pct


def _risk_adjusted(equity: list[EquityPoint]) -> tuple[float, float]:
    daily: dict[object, Decimal] = {}
    for point in equity:
        daily[point.time.date()] = point.equity
    values = [value for _, value in sorted(daily.items())]
    returns = [
        float((current - previous) / previous)
        for previous, current in pairwise(values)
        if previous > 0
    ]
    if not returns:
        return 0.0, 0.0
    average = statistics.fmean(returns)
    deviation = statistics.stdev(returns) if len(returns) > 1 else 0.0
    sharpe = average / deviation * math.sqrt(_DAYS) if deviation > 0 else 0.0
    downside = math.sqrt(sum(min(value, 0.0) ** 2 for value in returns) / len(returns))
    sortino = average / downside * math.sqrt(_DAYS) if downside > 0 else 0.0
    return sharpe, sortino


def _exposure(trades: list[Trade], equity: list[EquityPoint]) -> float:
    if len(equity) < 2:
        return 0.0
    span = (equity[-1].time - equity[0].time).total_seconds()
    if span <= 0:
        return 0.0
    held = sum((trade.exit_time - trade.entry_time).total_seconds() for trade in trades)
    return min(1.0, held / span)


def _pct(value: Decimal | float) -> Decimal:
    return _q(float(value) * 100)


def _q(value: Decimal | float) -> Decimal:
    return Decimal(str(value)).quantize(_DECIMALS)


def _utc(value: datetime, field: str) -> datetime:
    if value.tzinfo is None:
        raise ValueError(f"{field} must be timezone-aware")
    return value.astimezone(UTC)
