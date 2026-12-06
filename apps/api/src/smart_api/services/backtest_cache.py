"""Coverage gate and canonical cache key for backtest submissions."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from smart_marketdata.service import CoverageDecision, CoverageService

from smart_api.schemas.backtest import BacktestSnapshot

COSTS_MODEL = "v1"


@dataclass(frozen=True, slots=True)
class CoverageGate:
    ok: bool
    data_version: str | None
    failure: CoverageDecision | None
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class SubmissionPlan:
    queued: bool
    cache_key: str | None
    coverage: CoverageGate


def cache_key(
    snapshot: BacktestSnapshot,
    *,
    data_version: str,
    costs_model: str = COSTS_MODEL,
) -> str:
    if not data_version:
        raise ValueError("data_version is required")
    payload: dict[str, Any] = {
        "strategy_key": snapshot.strategy.strategy_key,
        "version": snapshot.strategy.version,
        "params": snapshot.strategy.params,
        "symbols": snapshot.symbols,
        "timeframe": snapshot.timeframe.value,
        "start": snapshot.start.isoformat(),
        "end": snapshot.end.isoformat(),
        "initial_balance": str(snapshot.initial_balance),
        "leverage": snapshot.leverage,
        "risk_percent": str(snapshot.risk_percent),
        "data_version": data_version,
        "costs_model": costs_model,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return f"sha256:{hashlib.sha256(canonical.encode('utf-8')).hexdigest()}"


def coverage_gate(snapshot: BacktestSnapshot, service: CoverageService) -> CoverageGate:
    versions: set[str] = set()
    for symbol in snapshot.symbols:
        decision = service.check(symbol, snapshot.timeframe, snapshot.start, snapshot.end)
        if not decision.covered:
            return CoverageGate(
                ok=False,
                data_version=None,
                failure=decision,
                reason="insufficient_coverage",
            )
        if decision.data_version is None:
            return CoverageGate(
                ok=False,
                data_version=None,
                failure=decision,
                reason="missing_data_version",
            )
        versions.add(decision.data_version)
    if len(versions) != 1:
        return CoverageGate(
            ok=False,
            data_version=None,
            failure=None,
            reason="data_version_mismatch",
        )
    return CoverageGate(ok=True, data_version=versions.pop(), failure=None)


def prepare_submission(
    snapshot: BacktestSnapshot,
    service: CoverageService,
) -> SubmissionPlan:
    gate = coverage_gate(snapshot, service)
    if not gate.ok:
        return SubmissionPlan(queued=False, cache_key=None, coverage=gate)
    return SubmissionPlan(
        queued=True,
        cache_key=cache_key(snapshot, data_version=gate.data_version or ""),
        coverage=gate,
    )
