"""Plan two backtests that differ only by strategy version and params."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from smart_api.models.strategy import StrategyVersion
from smart_api.schemas.backtest import BacktestSnapshot
from smart_api.schemas.backtest_compare import MetricDelta
from smart_api.services.backtest_cache import cache_key
from smart_api.services.backtest_compare import compare_summaries


@dataclass(frozen=True, slots=True)
class VersionPair:
    current: BacktestSnapshot
    candidate: BacktestSnapshot
    current_key: str
    candidate_key: str


def plan_pair(
    base: BacktestSnapshot,
    current: StrategyVersion,
    candidate: StrategyVersion,
    *,
    current_params: dict[str, Any],
    candidate_params: dict[str, Any],
    data_version: str,
) -> VersionPair:
    current_snapshot = base.model_copy(
        update={
            "strategy": base.strategy.model_copy(
                update={"version": current.version, "params": current_params}
            ),
            "content_hash": current.content_hash,
        }
    )
    candidate_snapshot = base.model_copy(
        update={
            "strategy": base.strategy.model_copy(
                update={"version": candidate.version, "params": candidate_params}
            ),
            "content_hash": candidate.content_hash,
        }
    )
    current_key = cache_key(current_snapshot, data_version=data_version)
    candidate_key = cache_key(candidate_snapshot, data_version=data_version)
    return VersionPair(current_snapshot, candidate_snapshot, current_key, candidate_key)


def compare_results(
    first: dict[str, Any],
    second: dict[str, Any],
) -> dict[str, MetricDelta]:
    return compare_summaries(first, second)
