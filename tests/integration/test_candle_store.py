"""Parquet candle store round-trip, partitioning and schema guards."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pyarrow.parquet as pq
import pytest
from smart_marketdata.store import (
    SCHEMA_VERSION,
    ParquetCandleStore,
    UnsupportedSchema,
)
from smart_marketdata.types import Candle, Timeframe

JAN = datetime(2026, 1, 31, 23, 45, tzinfo=UTC)
FEB = datetime(2026, 2, 1, 0, 0, tzinfo=UTC)


def candle(open_time: datetime, price: str = "1.10000") -> Candle:
    value = Decimal(price)
    return Candle(
        symbol="EURUSD",
        timeframe=Timeframe.M15,
        open_time=open_time,
        open=value,
        high=value + Decimal("0.00100"),
        low=value - Decimal("0.00100"),
        close=value + Decimal("0.00050"),
        tick_volume=100,
        spread=Decimal("0.00010"),
    )


def test_monthly_partition_and_exact_round_trip(tmp_path: Path) -> None:
    store = ParquetCandleStore(tmp_path, broker="test")
    january = candle(JAN)
    february = candle(FEB, "1.10100")

    store.write("eurusd", Timeframe.M15, [january, february])

    january_path = tmp_path / "TEST" / "EURUSD" / "M15" / "2026" / "01.parquet"
    february_path = tmp_path / "TEST" / "EURUSD" / "M15" / "2026" / "02.parquet"
    assert january_path.exists()
    assert february_path.exists()
    metadata = pq.read_table(january_path).schema.metadata or {}
    assert metadata[b"smart_schema_version"] == str(SCHEMA_VERSION).encode()

    stored = list(
        store.read(
            "EURUSD",
            Timeframe.M15,
            datetime(2026, 1, 1, tzinfo=UTC),
            datetime(2026, 3, 1, tzinfo=UTC),
        )
    )
    assert stored == [january, february]


def test_rewriting_a_month_deduplicates_by_open_time(tmp_path: Path) -> None:
    store = ParquetCandleStore(tmp_path, broker="test")
    first = candle(JAN)
    updated = candle(JAN, "1.10200")
    store.write("EURUSD", Timeframe.M15, [first])
    store.write("EURUSD", Timeframe.M15, [updated])

    stored = list(
        store.read(
            "EURUSD",
            Timeframe.M15,
            datetime(2026, 1, 1, tzinfo=UTC),
            datetime(2026, 2, 1, tzinfo=UTC),
        )
    )
    assert stored == [updated]


def test_partial_range_and_empty_store(tmp_path: Path) -> None:
    store = ParquetCandleStore(tmp_path, broker="test")
    assert (
        list(
            store.read(
                "EURUSD",
                Timeframe.M15,
                datetime(2026, 1, 1, tzinfo=UTC),
                datetime(2026, 2, 1, tzinfo=UTC),
            )
        )
        == []
    )

    store.write("EURUSD", Timeframe.M15, [candle(JAN), candle(FEB, "1.10100")])
    partial = list(
        store.read(
            "EURUSD",
            Timeframe.M15,
            datetime(2026, 2, 1, tzinfo=UTC),
            datetime(2026, 3, 1, tzinfo=UTC),
        )
    )
    assert partial == [candle(FEB, "1.10100")]


def test_unknown_schema_version_is_rejected(tmp_path: Path) -> None:
    store = ParquetCandleStore(tmp_path, broker="test")
    store.write("EURUSD", Timeframe.M15, [candle(JAN)])
    path = tmp_path / "TEST" / "EURUSD" / "M15" / "2026" / "01.parquet"
    table = pq.read_table(path)
    metadata = dict(table.schema.metadata or {})
    metadata[b"smart_schema_version"] = b"99"
    pq.write_table(table.replace_schema_metadata(metadata), path)

    with pytest.raises(UnsupportedSchema):
        list(
            store.read(
                "EURUSD",
                Timeframe.M15,
                datetime(2026, 1, 1, tzinfo=UTC),
                datetime(2026, 2, 1, tzinfo=UTC),
            )
        )


def test_invalid_symbols_and_ranges_are_rejected(tmp_path: Path) -> None:
    store = ParquetCandleStore(tmp_path, broker="test")
    with pytest.raises(ValueError, match="symbol"):
        store.write("../EURUSD", Timeframe.M15, [candle(JAN)])
    with pytest.raises(ValueError, match="range"):
        list(
            store.read(
                "EURUSD",
                Timeframe.M15,
                datetime(2026, 1, 1, tzinfo=UTC),
                datetime(2025, 1, 1, tzinfo=UTC),
            )
        )
    with pytest.raises(ValueError, match="timezone-aware"):
        list(
            store.read(
                "EURUSD",
                Timeframe.M15,
                datetime(2026, 1, 1),  # noqa: DTZ001 - intentional naive test
                datetime(2026, 2, 1),  # noqa: DTZ001 - intentional naive test
            )
        )
    with pytest.raises(ValueError, match="symbol/timeframe"):
        store.write(
            "EURUSD",
            Timeframe.M15,
            [candle(JAN), replace(candle(FEB), symbol="GBPUSD")],
        )
