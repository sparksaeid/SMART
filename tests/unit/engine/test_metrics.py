"""Hand-computed FR-054 metric fixture and edge cases."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from smart_engine.metrics import EquityPoint, Trade, compute_metrics
from smart_engine.types import Side

JAN = datetime(2026, 1, 1, tzinfo=UTC)


def at(day: int, hour: int = 0) -> datetime:
    return datetime(2026, 1, day, hour, tzinfo=UTC)


def fixture() -> tuple[list[Trade], list[EquityPoint]]:
    trades = [
        Trade(Side.BUY, at(2, 10), at(2, 12), Decimal("100"), Decimal("2")),
        Trade(Side.SELL, at(3, 14), at(3, 16), Decimal("-50"), Decimal("-1")),
        Trade(
            Side.BUY,
            at(4, 9),
            at(4, 9) + timedelta(minutes=30),
            Decimal("100"),
            Decimal("1.5"),
        ),
    ]
    equity = [
        EquityPoint(at(1), Decimal("1000")),
        EquityPoint(at(2, 12), Decimal("1100")),
        EquityPoint(at(3, 16), Decimal("1050")),
        EquityPoint(at(4, 10), Decimal("1150")),
    ]
    return trades, equity


def test_hand_computed_fixture_matches_every_metric() -> None:
    trades, equity = fixture()
    metrics = compute_metrics(trades, equity, Decimal("1000"))

    assert metrics.initial_balance == Decimal("1000.0000")
    assert metrics.final_equity == Decimal("1150.0000")
    assert metrics.net_profit == Decimal("150.0000")
    assert metrics.return_pct == Decimal("15.0000")
    assert metrics.max_drawdown == Decimal("50.0000")
    assert metrics.max_drawdown_pct == Decimal("4.5455")
    assert metrics.sharpe == Decimal("9.5910")
    assert metrics.sortino == Decimal("30.2014")
    assert metrics.profit_factor == Decimal("4.0000")
    assert metrics.expectancy == Decimal("50.0000")
    assert metrics.win_rate == Decimal("66.6667")
    assert metrics.avg_win == Decimal("100.0000")
    assert metrics.avg_loss == Decimal("-50.0000")
    assert metrics.trade_count == 3
    assert metrics.avg_holding_minutes == Decimal("90.0000")
    assert metrics.exposure == Decimal("0.0549")
    assert metrics.monthly == {"2026-01": Decimal("150.0000")}
    assert metrics.r_distribution == {
        "<-2": 0,
        "-2..-1": 0,
        "-1..0": 1,
        "0..1": 0,
        "1..2": 1,
        "2..3": 1,
        ">3": 0,
    }
    assert metrics.long.trades == 2
    assert metrics.long.wins == 2
    assert metrics.long.net_pnl == Decimal("200.0000")
    assert metrics.short.trades == 1
    assert metrics.short.net_pnl == Decimal("-50.0000")
    assert metrics.weekdays["Friday"].net_pnl == Decimal("100.0000")
    assert metrics.weekdays["Saturday"].net_pnl == Decimal("-50.0000")
    assert metrics.sessions["london"].trades == 2
    assert metrics.sessions["new_york"].trades == 1


def test_empty_flat_and_lossless_inputs() -> None:
    empty = compute_metrics([], [], Decimal("1000"))
    assert empty.net_profit == 0
    assert empty.profit_factor is None
    assert empty.win_rate == 0
    assert empty.sharpe == 0
    assert empty.exposure == 0

    lossless = compute_metrics(
        [Trade(Side.BUY, at(2, 10), at(2, 11), Decimal("10"))],
        [EquityPoint(at(1), Decimal("1000")), EquityPoint(at(2), Decimal("1010"))],
        Decimal("1000"),
    )
    assert lossless.profit_factor is None


def test_trade_validation_and_drawdown_peak() -> None:
    with pytest.raises(ValueError, match="before entry"):
        Trade(Side.BUY, at(2, 12), at(2, 10), Decimal("1"))
    naive = datetime(2026, 1, 1)  # noqa: DTZ001 - intentional naive test
    with pytest.raises(ValueError, match="timezone-aware"):
        Trade(Side.BUY, naive, at(2), Decimal("1"))
    with pytest.raises(ValueError, match="positive"):
        compute_metrics([], [], Decimal("0"))

    metrics = compute_metrics(
        [],
        [
            EquityPoint(at(1), Decimal("1000")),
            EquityPoint(at(2), Decimal("1200")),
            EquityPoint(at(3), Decimal("900")),
        ],
        Decimal("1000"),
    )
    assert metrics.max_drawdown == Decimal("300.0000")
    assert metrics.max_drawdown_pct == Decimal("25.0000")
