"""Strict backtest request and frozen preflight snapshot tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.schemas.backtest import BacktestRequest
from smart_api.services.backtest_preflight import (
    PreflightError,
    build_snapshot,
    run_from_snapshot,
)
from smart_marketdata.types import Timeframe

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)


def objects() -> tuple[StrategyInstance, StrategyVersion]:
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
        content_hash="sha256:" + "a" * 64,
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
    return instance, version


def request(instance_id: object, **overrides: object) -> BacktestRequest:
    payload: dict[str, object] = {
        "instance_id": instance_id,
        "symbols": ["eurusd", "EURUSD"],
        "timeframe": "M15",
        "start": NOW,
        "end": NOW + timedelta(days=30),
    }
    payload.update(overrides)
    return BacktestRequest(**payload)


def test_request_is_strict_and_normalizes_symbols() -> None:
    payload = request(uuid4())

    assert payload.symbols == ["EURUSD"]
    assert payload.timeframe is Timeframe.M15
    assert payload.initial_balance == Decimal("10000")
    with pytest.raises(ValidationError):
        request(uuid4(), extra=1)
    with pytest.raises(ValidationError):
        request(uuid4(), symbols=[])
    with pytest.raises(ValidationError):
        request(uuid4(), symbols=["../EURUSD"])
    with pytest.raises(ValidationError):
        request(uuid4(), leverage=0)
    with pytest.raises(ValidationError):
        request(uuid4(), risk_percent=Decimal("0"))
    with pytest.raises(ValidationError):
        naive = datetime(2026, 1, 1)  # noqa: DTZ001 - intentional naive test
        request(uuid4(), start=naive)
    with pytest.raises(ValidationError):
        request(uuid4(), end=NOW)


def test_snapshot_is_frozen_and_hash_is_stable() -> None:
    instance, version = objects()
    req = request(instance.id)
    snapshot = build_snapshot(instance, version, req, now=NOW)
    repeated = build_snapshot(instance, version, req, now=NOW)

    assert snapshot.strategy.strategy_key == "smart"
    assert snapshot.strategy.version == "1.0.0"
    assert snapshot.strategy.params == {"lookback": 20}
    assert snapshot.symbols == ["EURUSD"]
    assert snapshot.content_hash == repeated.content_hash
    assert snapshot.content_hash.startswith("sha256:")
    with pytest.raises(ValidationError):
        snapshot.leverage = 200  # type: ignore[misc]

    changed = build_snapshot(
        instance,
        version,
        request(instance.id, initial_balance=Decimal("20000")),
        now=NOW,
    )
    assert changed.content_hash != snapshot.content_hash


def test_preflight_rejects_unrunnable_inputs() -> None:
    instance, version = objects()
    version.status = "draft"
    with pytest.raises(PreflightError, match="published"):
        build_snapshot(instance, version, request(instance.id), now=NOW)

    instance, version = objects()
    instance.status = "archived"
    with pytest.raises(PreflightError, match="runnable"):
        build_snapshot(instance, version, request(instance.id), now=NOW)

    instance, version = objects()
    with pytest.raises(PreflightError, match="does not match"):
        build_snapshot(instance, version, request(uuid4()), now=NOW)

    instance, version = objects()
    instance.params = {}
    with pytest.raises(PreflightError, match="parameters"):
        build_snapshot(instance, version, request(instance.id), now=NOW)


def test_run_snapshot_keeps_the_pinned_instance() -> None:
    instance, version = objects()
    snapshot = build_snapshot(instance, version, request(instance.id), now=NOW)
    run = run_from_snapshot(snapshot, user_id=instance.user_id)

    assert run.status == "queued"
    assert run.strategy_instance_id == instance.id
    assert run.request_snapshot["content_hash"] == snapshot.content_hash
