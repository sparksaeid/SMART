"""Coverage gate returns available ranges and never queues uncovered runs."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.schemas.backtest import BacktestRequest, BacktestSnapshot
from smart_api.services.backtest_cache import prepare_submission
from smart_api.services.backtest_preflight import build_snapshot
from smart_marketdata.coverage import Coverage, CoverageRange, Manifest
from smart_marketdata.service import CoverageService
from smart_marketdata.types import Timeframe

pytestmark = pytest.mark.integration

JAN = datetime(2026, 1, 1, tzinfo=UTC)
FEB = datetime(2026, 2, 1, tzinfo=UTC)
MAR = datetime(2026, 3, 1, tzinfo=UTC)
SYNC = datetime(2026, 2, 1, 1, 0, tzinfo=UTC)


def snapshot(end: datetime) -> BacktestSnapshot:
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
        published_at=JAN,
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
        start=JAN,
        end=end,
        initial_balance=Decimal("10000"),
    )
    return build_snapshot(instance, version, request, now=SYNC)


def seed_manifest(root: Path) -> str:
    coverage = Coverage(
        symbol="EURUSD",
        timeframe=Timeframe.M15,
        ranges=(CoverageRange(JAN, FEB),),
        rows=100,
        last_sync=SYNC,
    )
    manifest = Manifest(broker="paper", entries={"EURUSD:M15": coverage})
    path = root / "manifests" / "paper" / "EURUSD-M15.json"
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps({**manifest.as_dict(), "data_version": manifest.data_version}),
        encoding="utf-8",
    )
    return manifest.data_version


def test_covered_submission_gets_a_key_and_job(tmp_path: Path) -> None:
    data_version = seed_manifest(tmp_path)
    service = CoverageService(tmp_path, broker="paper")

    plan = prepare_submission(snapshot(FEB), service)

    assert plan.queued is True
    assert plan.cache_key is not None
    assert plan.cache_key.startswith("sha256:")
    assert plan.coverage.data_version == data_version
    assert plan.coverage.failure is None


def test_uncovered_submission_returns_the_available_range_and_no_job(
    tmp_path: Path,
) -> None:
    seed_manifest(tmp_path)
    service = CoverageService(tmp_path, broker="paper")

    plan = prepare_submission(snapshot(MAR), service)

    assert plan.queued is False
    assert plan.cache_key is None
    assert plan.coverage.ok is False
    assert plan.coverage.reason == "insufficient_coverage"
    assert plan.coverage.failure is not None
    assert plan.coverage.failure.available_start == JAN
    assert plan.coverage.failure.available_end == FEB
