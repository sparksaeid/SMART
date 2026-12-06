"""Coverage merging and deterministic data_version tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from smart_marketdata.coverage import Coverage, CoverageRange, Manifest, data_version
from smart_marketdata.types import Timeframe

JAN = CoverageRange(datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 2, 1, tzinfo=UTC))
FEB = CoverageRange(datetime(2026, 2, 1, tzinfo=UTC), datetime(2026, 3, 1, tzinfo=UTC))
PART = CoverageRange(datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 1, 15, tzinfo=UTC))
SYNC = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)


def coverage(ranges: tuple[CoverageRange, ...]) -> Coverage:
    return Coverage(
        symbol="eurusd",
        timeframe=Timeframe.M15,
        ranges=ranges,
        rows=100,
        last_sync=SYNC,
        quality_flags=("gaps",),
    )


def test_ranges_validate_and_merge_overlaps_and_adjacent_edges() -> None:
    merged = coverage((JAN, PART, FEB))
    assert merged.ranges == (CoverageRange(JAN.start, FEB.end),)

    with pytest.raises(ValueError, match="before start"):
        CoverageRange(FEB.start, JAN.start)
    naive_start = datetime(2026, 1, 1)  # noqa: DTZ001 - intentional naive test
    naive_end = datetime(2026, 2, 1)  # noqa: DTZ001 - intentional naive test
    with pytest.raises(ValueError, match="timezone-aware"):
        CoverageRange(naive_start, naive_end)


def test_coverage_uses_half_open_ranges() -> None:
    merged = coverage((JAN,))
    assert merged.symbol == "EURUSD"
    assert merged.covers(datetime(2026, 1, 15, tzinfo=UTC))
    assert not merged.covers(datetime(2026, 2, 1, tzinfo=UTC))
    assert not merged.covers(datetime(2025, 12, 31, tzinfo=UTC))


def test_add_range_returns_a_merged_coverage() -> None:
    added = coverage((JAN,)).add(FEB)
    assert added.ranges == (CoverageRange(JAN.start, FEB.end),)
    assert added.rows == 100
    assert added.quality_flags == ("gaps",)


def test_manifest_data_version_is_order_independent() -> None:
    first = Manifest(
        broker="paper",
        entries={
            "EURUSD:M15": coverage((JAN,)),
            "EURUSD:H1": coverage((FEB,)),
        },
    )
    second = Manifest(
        broker="paper",
        entries={
            "EURUSD:H1": coverage((FEB,)),
            "EURUSD:M15": coverage((JAN,)),
        },
    )

    assert first.data_version == second.data_version
    assert first.data_version.startswith("sha256:")
    assert len(first.data_version) == 71


def test_adding_a_month_changes_the_version_deterministically() -> None:
    base = Manifest(broker="paper", entries={"EURUSD:M15": coverage((JAN,))})
    extended = Manifest(broker="paper", entries={"EURUSD:M15": coverage((JAN, FEB))})
    repeated = Manifest(broker="paper", entries={"EURUSD:M15": coverage((JAN, FEB))})

    assert base.data_version != extended.data_version
    assert extended.data_version == repeated.data_version


def test_payload_defaults_are_canonical() -> None:
    payload = {
        "when": datetime(2026, 1, 1, tzinfo=UTC) + timedelta(hours=1),
        "timeframe": Timeframe.H1,
        "price": Decimal("1.10000"),
    }
    assert data_version(payload) == data_version(dict(reversed(list(payload.items()))))
    with pytest.raises(TypeError):
        data_version({"bad": object()})
