"""Quality checks detect every injected defect with ranges."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from smart_marketdata.quality import QualityCode, check_candles
from smart_marketdata.types import Candle, Timeframe

START = datetime(2026, 12, 6, 10, 0, tzinfo=UTC)


def bar(index: int, **overrides: object) -> Candle:
    moment = START + timedelta(minutes=index)
    payload: dict[str, object] = {
        "symbol": "EURUSD",
        "timeframe": Timeframe.M1,
        "open_time": moment,
        "open": Decimal("1.10000"),
        "high": Decimal("1.10020"),
        "low": Decimal("1.09980"),
        "close": Decimal("1.10005"),
        "tick_volume": 10,
        "spread": Decimal("0.00010"),
    }
    payload.update(overrides)
    return Candle(**payload)  # type: ignore[arg-type]


def test_clean_candles_pass() -> None:
    report = check_candles([bar(0), bar(1), bar(2)])

    assert report.ok is True
    assert report.flags == ()
    assert report.rows == 3
    assert report.as_dict()["ok"] is True


def test_gap_reports_the_missing_range() -> None:
    report = check_candles([bar(0), bar(2)])
    gap = next(issue for issue in report.issues if issue.code is QualityCode.GAP)

    assert gap.start == START + timedelta(minutes=1)
    assert gap.end == START + timedelta(minutes=2)
    assert gap.count == 1


def test_unsorted_and_duplicate_inputs_are_reported() -> None:
    report = check_candles([bar(1), bar(0), bar(0)])
    codes = {issue.code for issue in report.issues}

    assert QualityCode.UNSORTED in codes
    assert QualityCode.DUPLICATE in codes
    duplicate = next(issue for issue in report.issues if issue.code is QualityCode.DUPLICATE)
    assert duplicate.start == START
    assert duplicate.count == 1


def test_outlier_volume_and_spread_defects() -> None:
    outlier = bar(
        0,
        high=Decimal("1.20000"),
        low=Decimal("1.00000"),
        close=Decimal("1.10000"),
        tick_volume=0,
        spread=None,
    )
    wide = bar(1, spread=Decimal("0.00050"))
    report = check_candles([outlier, wide], max_spread=Decimal("0.00010"))
    codes = {issue.code for issue in report.issues}

    assert {
        QualityCode.OUTLIER,
        QualityCode.ZERO_VOLUME,
        QualityCode.MISSING_SPREAD,
        QualityCode.WIDE_SPREAD,
    } <= codes
    assert report.flags == tuple(sorted(code.value for code in codes))


def test_invalid_reports_and_configuration() -> None:
    with pytest.raises(ValueError, match="at least one"):
        check_candles([])
    with pytest.raises(ValueError, match="max_range_ratio"):
        check_candles([bar(0)], max_range_ratio=Decimal("0"))
    with pytest.raises(ValueError, match="max_spread"):
        check_candles([bar(0)], max_spread=Decimal("0"))
    with pytest.raises(ValueError, match="share one symbol"):
        check_candles([bar(0), bar(1, symbol="GBPUSD")])
