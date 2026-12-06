"""Canonical cache key and coverage submission planning."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.schemas.backtest import BacktestRequest, BacktestSnapshot
from smart_api.services.backtest_cache import cache_key
from smart_api.services.backtest_preflight import build_snapshot

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
DATA_VERSION = "sha256:" + "a" * 64


def snapshot(*, balance: str = "10000", now: datetime = NOW) -> BacktestSnapshot:
    strategy = Strategy(id=uuid4(), key="smart", name="Smart", description="Test")
    version = StrategyVersion(
        id=uuid4(),
        strategy_id=strategy.id,
        version="1.0.0",
        changelog_en="Initial.",
        changelog_fa="اولیه.",
        params_schema={"type": "object", "properties": {"lookback": {"type": "integer"}}},
        defaults={"lookback": 20},
        min_engine_version="1.0.0",
        content_hash="sha256:" + "b" * 64,
        status="published",
        published_at=NOW,
    )
    version.strategy = strategy
    instance = StrategyInstance(
        id=uuid4(),
        user_id=uuid4(),
        strategy_version_id=version.id,
        name="Smart 1.0.0",
        params={"lookback": 20},
        symbols=["EURUSD"],
        timeframe="M15",
        status="draft",
    )
    request = BacktestRequest(
        instance_id=instance.id,
        symbols=["EURUSD"],
        timeframe="M15",
        start=NOW,
        end=NOW + timedelta(days=30),
        initial_balance=Decimal(balance),
    )
    return build_snapshot(instance, version, request, now=now)


def test_same_inputs_have_the_same_key_even_at_another_time() -> None:
    first = snapshot(now=NOW)
    second = snapshot(now=NOW + timedelta(hours=1))

    assert cache_key(first, data_version=DATA_VERSION) == cache_key(
        second, data_version=DATA_VERSION
    )


def test_key_changes_with_data_version_balance_and_costs() -> None:
    base = snapshot()
    baseline = cache_key(base, data_version=DATA_VERSION)

    assert baseline.startswith("sha256:")
    assert len(baseline) == 71
    assert baseline != cache_key(base, data_version="sha256:" + "c" * 64)
    assert baseline != cache_key(snapshot(balance="20000"), data_version=DATA_VERSION)
    assert baseline != cache_key(base, data_version=DATA_VERSION, costs_model="v2")
