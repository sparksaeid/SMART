"""Build and validate the immutable preflight snapshot for a backtest."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any

from smart_marketdata.types import Timeframe

from smart_api.models.backtest import BacktestRun
from smart_api.models.strategy import StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.schemas.backtest import BacktestRequest, BacktestSnapshot, StrategySnapshot


class PreflightError(ValueError):
    """The instance/version/request cannot be used for a backtest."""


def build_snapshot(
    instance: StrategyInstance,
    version: StrategyVersion,
    request: BacktestRequest,
    *,
    now: datetime,
) -> BacktestSnapshot:
    if instance.strategy_version_id != version.id:
        raise PreflightError("instance is not pinned to this strategy version")
    if request.instance_id != instance.id:
        raise PreflightError("request instance does not match the snapshot")
    if version.status != "published":
        raise PreflightError("only published strategy versions can run")
    if instance.status not in {"draft", "active"}:
        raise PreflightError("instance is not runnable")
    if not instance.params:
        raise PreflightError("instance has no parameters")
    return _snapshot(instance, version, dict(instance.params), request, now)


def build_snapshot_for_version(
    instance: StrategyInstance,
    pinned: StrategyVersion,
    version: StrategyVersion,
    params: dict[str, Any],
    request: BacktestRequest,
    *,
    now: datetime,
) -> BacktestSnapshot:
    if version.strategy_id != pinned.strategy_id:
        raise PreflightError("version belongs to a different strategy")
    if request.instance_id != instance.id:
        raise PreflightError("request instance does not match the snapshot")
    if version.status != "published":
        raise PreflightError("only published strategy versions can run")
    if instance.status not in {"draft", "active"}:
        raise PreflightError("instance is not runnable")
    if not params:
        raise PreflightError("version has no parameters")
    return _snapshot(instance, version, params, request, now)


def _snapshot(
    instance: StrategyInstance,
    version: StrategyVersion,
    params: dict[str, Any],
    request: BacktestRequest,
    now: datetime,
) -> BacktestSnapshot:
    strategy = StrategySnapshot(
        instance_id=instance.id,
        name=instance.name,
        strategy_key=version.strategy.key,
        version=version.version,
        params=params,
        symbols=list(instance.symbols),
        timeframe=Timeframe(instance.timeframe),
    )
    snapshot = BacktestSnapshot(
        strategy=strategy,
        symbols=request.symbols,
        timeframe=request.timeframe,
        start=request.start,
        end=request.end,
        initial_balance=request.initial_balance,
        leverage=request.leverage,
        risk_percent=request.risk_percent,
        created_at=now,
        content_hash="",
    )
    return snapshot.model_copy(update={"content_hash": snapshot_hash(snapshot)})


def snapshot_hash(snapshot: BacktestSnapshot) -> str:
    payload: dict[str, Any] = snapshot.model_dump(
        mode="json",
        exclude={"content_hash"},
    )
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def run_from_snapshot(snapshot: BacktestSnapshot, *, user_id: Any) -> BacktestRun:
    return BacktestRun(
        user_id=user_id,
        strategy_instance_id=snapshot.strategy.instance_id,
        request_snapshot=snapshot.model_dump(mode="json"),
        status="queued",
    )
