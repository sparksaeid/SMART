"""Backtest-both plans share market inputs and return valid deltas."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from smart_api.models.strategy import StrategyVersion
from smart_api.schemas.backtest import BacktestSnapshot, StrategySnapshot
from smart_api.services.version_compare import compare_results, plan_pair
from smart_marketdata.types import Timeframe

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)


def version(number: str, hash_seed: str) -> StrategyVersion:
    return StrategyVersion(
        id=uuid4(),
        strategy_id=uuid4(),
        version=number,
        status="published",
        published_at=NOW,
        changelog_en="Change.",
        changelog_fa="تغییر.",
        params_schema={"type": "object", "properties": {}},
        defaults={},
        min_engine_version="1.0.0",
        content_hash="sha256:" + hash_seed * 64,
    )


def snapshot() -> BacktestSnapshot:
    return BacktestSnapshot(
        strategy=StrategySnapshot(
            instance_id=uuid4(),
            name="Smart",
            strategy_key="smart",
            version="1.0.0",
            params={"lookback": 20},
            symbols=["EURUSD"],
            timeframe=Timeframe.M15,
        ),
        symbols=["EURUSD"],
        timeframe=Timeframe.M15,
        start=datetime(2026, 1, 1, tzinfo=UTC),
        end=datetime(2026, 2, 1, tzinfo=UTC),
        initial_balance=Decimal("10000"),
        leverage=100,
        risk_percent=Decimal("1"),
        created_at=NOW,
        content_hash="sha256:" + "a" * 64,
    )


def test_pair_shares_inputs_and_differs_only_by_version_params() -> None:
    current = version("1.0.0", "a")
    candidate = version("1.1.0", "b")
    pair = plan_pair(
        snapshot(),
        current,
        candidate,
        current_params={"lookback": 20},
        candidate_params={"lookback": 30},
        data_version="dv-1",
    )

    for field in (
        "symbols",
        "timeframe",
        "start",
        "end",
        "initial_balance",
        "leverage",
        "risk_percent",
    ):
        assert getattr(pair.current, field) == getattr(pair.candidate, field)
    assert pair.current.strategy.version == "1.0.0"
    assert pair.candidate.strategy.version == "1.1.0"
    assert pair.current.strategy.params == {"lookback": 20}
    assert pair.candidate.strategy.params == {"lookback": 30}
    assert pair.current.content_hash == current.content_hash
    assert pair.candidate.content_hash == candidate.content_hash
    assert pair.current_key != pair.candidate_key


def test_compare_returns_valid_metric_deltas() -> None:
    deltas = compare_results(
        {"net_profit": "100", "win_rate": "0.5"},
        {"net_profit": "150", "win_rate": "0.6"},
    )

    assert deltas["net_profit"].delta == "50"
    assert deltas["win_rate"].delta == "0.1"
    assert deltas["trade_count"].delta is None
