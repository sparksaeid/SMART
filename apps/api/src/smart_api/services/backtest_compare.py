"""Metric deltas for two stored backtest summaries."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from typing import Any

from smart_api.schemas.backtest_compare import MetricDelta

COMPARE_METRICS = (
    "net_profit",
    "return_pct",
    "max_drawdown_pct",
    "sharpe",
    "sortino",
    "profit_factor",
    "win_rate",
    "expectancy",
    "trade_count",
)


def compare_summaries(
    first: Mapping[str, Any],
    second: Mapping[str, Any],
) -> dict[str, MetricDelta]:
    deltas: dict[str, MetricDelta] = {}
    for metric in COMPARE_METRICS:
        left = _decimal(first.get(metric))
        right = _decimal(second.get(metric))
        delta = right - left if left is not None and right is not None else None
        deltas[metric] = MetricDelta(
            first=_format(left),
            second=_format(right),
            delta=_format(delta),
        )
    return deltas


def _decimal(value: Any) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return parsed if parsed.is_finite() else None


def _format(value: Decimal | None) -> str | None:
    return format(value, "f") if value is not None else None
