"""Hand-computed account statistics and calendar reconciliation."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from smart_engine.account_stats import compute_account_stats
from smart_engine.metrics import Trade
from smart_engine.types import Side

NOW = datetime(2026, 12, 5, 18, 0, tzinfo=UTC)


def trade(day: int, pnl: str, r: str | None) -> Trade:
    moment = datetime(2026, 12, day, 12, 0, tzinfo=UTC)
    return Trade(
        side=Side.BUY,
        entry_time=moment,
        exit_time=moment,
        pnl=Decimal(pnl),
        r_multiple=Decimal(r) if r is not None else None,
    )


def trades() -> list[Trade]:
    return [
        trade(1, "100", "2"),
        trade(2, "-40", "-1"),
        trade(3, "60", "2"),
        trade(4, "0", "0"),
        trade(5, "-20", "-1"),
    ]


def test_hand_computed_statistics_and_calendar() -> None:
    stats = compute_account_stats(trades(), now=NOW)

    assert stats.pnl_today == Decimal("-20")
    assert stats.pnl_week == Decimal("100")
    assert stats.pnl_month == Decimal("100")
    assert stats.total_trades == 5
    assert stats.wins == 2
    assert stats.losses == 2
    assert stats.breakeven == 1
    assert stats.win_rate == Decimal("0.4000")
    assert stats.profit_factor == Decimal("2.6667")
    assert stats.avg_r == Decimal("0.4000")
    assert stats.max_drawdown == Decimal("40")
    assert stats.best_trade == Decimal("100")
    assert stats.worst_trade == Decimal("-40")
    assert [day.profit for day in stats.calendar] == [
        Decimal("100"),
        Decimal("-40"),
        Decimal("60"),
        Decimal("0"),
        Decimal("-20"),
    ]
    assert [day.trades for day in stats.calendar] == [1, 1, 1, 1, 1]
    assert sum((day.profit for day in stats.calendar), Decimal("0")) == Decimal("100")


def test_order_does_not_change_the_statistics() -> None:
    expected = compute_account_stats(trades(), now=NOW)
    shuffled = compute_account_stats(list(reversed(trades())), now=NOW)

    assert shuffled == expected


def test_empty_and_lossless_sets_have_explicit_none_values() -> None:
    empty = compute_account_stats([], now=NOW)
    assert empty.total_trades == 0
    assert empty.win_rate == Decimal("0")
    assert empty.profit_factor is None
    assert empty.avg_r is None
    assert empty.max_drawdown == Decimal("0")
    assert empty.best_trade is None
    assert empty.calendar == ()

    winners = [trade(1, "10", "1"), trade(2, "20", None)]
    result = compute_account_stats(winners, now=NOW)
    assert result.profit_factor is None
    assert result.avg_r == Decimal("1.0000")


def test_naive_now_is_rejected() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        compute_account_stats(trades(), now=NOW.replace(tzinfo=None))
