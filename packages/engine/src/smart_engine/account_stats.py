"""Account-level P/L statistics and a daily calendar over closed trades."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from smart_core.money import ZERO

from smart_engine.metrics import Trade

_DECIMALS = Decimal("0.0001")


@dataclass(frozen=True, slots=True)
class DailyPnl:
    day: date
    profit: Decimal
    trades: int


@dataclass(frozen=True, slots=True)
class AccountStats:
    pnl_today: Decimal
    pnl_week: Decimal
    pnl_month: Decimal
    total_trades: int
    wins: int
    losses: int
    breakeven: int
    win_rate: Decimal
    profit_factor: Decimal | None
    avg_r: Decimal | None
    max_drawdown: Decimal
    best_trade: Decimal | None
    worst_trade: Decimal | None
    calendar: tuple[DailyPnl, ...]


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    return value.astimezone(UTC)


def _ratio(value: Decimal) -> Decimal:
    return value.quantize(_DECIMALS)


def _max_drawdown(trades: Sequence[Trade]) -> Decimal:
    equity = ZERO
    peak = ZERO
    worst = ZERO
    for trade in trades:
        equity += trade.pnl
        peak = max(peak, equity)
        worst = max(worst, peak - equity)
    return worst


def compute_account_stats(
    trades: Sequence[Trade],
    *,
    now: datetime,
) -> AccountStats:
    resolved_now = _utc(now)
    today = resolved_now.date()
    week_start = today - timedelta(days=today.weekday())
    month_start = today.replace(day=1)
    ordered = sorted(trades, key=lambda trade: trade.exit_time)

    wins = sum(1 for trade in ordered if trade.pnl > 0)
    losses = sum(1 for trade in ordered if trade.pnl < 0)
    breakeven = sum(1 for trade in ordered if trade.pnl == 0)
    total = len(ordered)
    gross_profit = sum((trade.pnl for trade in ordered if trade.pnl > 0), ZERO)
    gross_loss = sum((-trade.pnl for trade in ordered if trade.pnl < 0), ZERO)
    r_values = [trade.r_multiple for trade in ordered if trade.r_multiple is not None]

    calendar_profit: dict[date, Decimal] = defaultdict(lambda: ZERO)
    calendar_count: dict[date, int] = defaultdict(int)
    for trade in ordered:
        day = trade.exit_time.date()
        calendar_profit[day] += trade.pnl
        calendar_count[day] += 1

    return AccountStats(
        pnl_today=sum((trade.pnl for trade in ordered if trade.exit_time.date() == today), ZERO),
        pnl_week=sum(
            (trade.pnl for trade in ordered if trade.exit_time.date() >= week_start), ZERO
        ),
        pnl_month=sum(
            (trade.pnl for trade in ordered if trade.exit_time.date() >= month_start), ZERO
        ),
        total_trades=total,
        wins=wins,
        losses=losses,
        breakeven=breakeven,
        win_rate=_ratio(Decimal(wins) / Decimal(total)) if total else ZERO,
        profit_factor=_ratio(gross_profit / gross_loss) if gross_loss > 0 else None,
        avg_r=_ratio(sum(r_values, ZERO) / Decimal(len(r_values))) if r_values else None,
        max_drawdown=_max_drawdown(ordered),
        best_trade=max((trade.pnl for trade in ordered), default=None),
        worst_trade=min((trade.pnl for trade in ordered), default=None),
        calendar=tuple(
            DailyPnl(
                day=day,
                profit=calendar_profit[day],
                trades=calendar_count[day],
            )
            for day in sorted(calendar_profit)
        ),
    )
