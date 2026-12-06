"""Deterministic candle quality checks with stable reason codes and ranges."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from itertools import pairwise
from typing import Any

from smart_marketdata.types import Candle, Timeframe


class QualityCode(StrEnum):
    GAP = "gap"
    DUPLICATE = "duplicate"
    OUTLIER = "outlier"
    ZERO_VOLUME = "zero_volume"
    MISSING_SPREAD = "missing_spread"
    WIDE_SPREAD = "wide_spread"
    UNSORTED = "unsorted"


@dataclass(frozen=True, slots=True)
class QualityIssue:
    code: QualityCode
    symbol: str
    timeframe: Timeframe
    start: datetime
    end: datetime
    count: int = 1
    detail: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "code": self.code.value,
            "symbol": self.symbol,
            "timeframe": self.timeframe.value,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "count": self.count,
            "detail": self.detail,
        }


@dataclass(frozen=True, slots=True)
class QualityReport:
    symbol: str
    timeframe: Timeframe
    rows: int
    issues: tuple[QualityIssue, ...]

    @property
    def ok(self) -> bool:
        return not self.issues

    @property
    def flags(self) -> tuple[str, ...]:
        return tuple(sorted({issue.code.value for issue in self.issues}))

    def as_dict(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "timeframe": self.timeframe.value,
            "rows": self.rows,
            "ok": self.ok,
            "flags": list(self.flags),
            "issues": [issue.as_dict() for issue in self.issues],
        }


def check_candles(
    candles: Sequence[Candle],
    *,
    max_range_ratio: Decimal = Decimal("0.1"),
    max_spread: Decimal | None = None,
) -> QualityReport:
    if not candles:
        raise ValueError("at least one candle is required")
    if max_range_ratio <= 0:
        raise ValueError("max_range_ratio must be positive")
    if max_spread is not None and max_spread <= 0:
        raise ValueError("max_spread must be positive")

    first = candles[0]
    if any(
        candle.symbol != first.symbol or candle.timeframe is not first.timeframe
        for candle in candles
    ):
        raise ValueError("candles must share one symbol and timeframe")

    issues: list[QualityIssue] = []
    moments = [candle.open_time for candle in candles]
    if moments != sorted(moments):
        issues.append(
            _issue(
                QualityCode.UNSORTED,
                first,
                min(moments),
                max(moments),
                count=len(candles),
            )
        )

    counts = Counter(moments)
    for moment, count in counts.items():
        if count > 1:
            issues.append(
                _issue(
                    QualityCode.DUPLICATE,
                    first,
                    moment,
                    moment,
                    count=count - 1,
                )
            )

    unique = sorted(counts)
    duration = first.timeframe.duration
    for previous, current in pairwise(unique):
        expected = previous + duration
        if current > expected:
            missing = max(1, int((current - expected) // duration))
            issues.append(_issue(QualityCode.GAP, first, expected, current, count=missing))

    for candle in candles:
        if candle.tick_volume == 0:
            issues.append(
                _issue(QualityCode.ZERO_VOLUME, candle, candle.open_time, candle.open_time)
            )
        if candle.spread is None:
            issues.append(
                _issue(QualityCode.MISSING_SPREAD, candle, candle.open_time, candle.open_time)
            )
        elif max_spread is not None and candle.spread > max_spread:
            issues.append(
                _issue(
                    QualityCode.WIDE_SPREAD,
                    candle,
                    candle.open_time,
                    candle.open_time,
                    detail=format(candle.spread, "f"),
                )
            )
        body = (candle.high - candle.low) / candle.close
        if body > max_range_ratio:
            issues.append(
                _issue(
                    QualityCode.OUTLIER,
                    candle,
                    candle.open_time,
                    candle.open_time,
                    detail=format(body, "f"),
                )
            )

    issues.sort(key=lambda issue: (issue.start, issue.end, issue.code.value))
    return QualityReport(
        symbol=first.symbol,
        timeframe=first.timeframe,
        rows=len(candles),
        issues=tuple(issues),
    )


def _issue(
    code: QualityCode,
    candle: Candle,
    start: datetime,
    end: datetime,
    *,
    count: int = 1,
    detail: str = "",
) -> QualityIssue:
    return QualityIssue(
        code=code,
        symbol=candle.symbol,
        timeframe=candle.timeframe,
        start=start.astimezone(UTC),
        end=end.astimezone(UTC),
        count=count,
        detail=detail,
    )
