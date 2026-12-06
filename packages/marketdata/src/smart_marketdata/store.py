"""Monthly Parquet candle store with exact Decimal string encoding."""

from __future__ import annotations

import os
import re
from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from smart_marketdata.types import Candle, Timeframe

SCHEMA_VERSION = 1
_FRAGMENT = re.compile(r"^[A-Za-z0-9._-]{1,32}$")
_ENCODING = "decimal-string"

SCHEMA = pa.schema(
    [
        pa.field("symbol", pa.string(), nullable=False),
        pa.field("timeframe", pa.string(), nullable=False),
        pa.field("open_time", pa.timestamp("us", tz="UTC"), nullable=False),
        pa.field("open", pa.string(), nullable=False),
        pa.field("high", pa.string(), nullable=False),
        pa.field("low", pa.string(), nullable=False),
        pa.field("close", pa.string(), nullable=False),
        pa.field("tick_volume", pa.int64(), nullable=False),
        pa.field("spread", pa.string(), nullable=True),
    ],
    metadata={
        b"smart_schema_version": str(SCHEMA_VERSION).encode(),
        b"smart_decimal_encoding": _ENCODING.encode(),
    },
)


class CandleStoreError(RuntimeError):
    """Base error for candle store operations."""


class UnsupportedSchema(CandleStoreError):
    """The Parquet file uses an unknown schema version."""


class ParquetCandleStore:
    def __init__(self, root: str | Path, *, broker: str) -> None:
        self.root = Path(root)
        self.broker = _fragment(broker, "broker")

    def write(self, symbol: str, timeframe: Timeframe, candles: list[Candle]) -> None:
        if not candles:
            return
        normalized = _fragment(symbol, "symbol")
        if any(item.symbol != normalized or item.timeframe is not timeframe for item in candles):
            raise ValueError("candles do not match the symbol/timeframe")
        months: dict[tuple[int, int], list[Candle]] = {}
        for candle in candles:
            key = (candle.open_time.year, candle.open_time.month)
            months.setdefault(key, []).append(candle)
        for (year, month), items in months.items():
            path = self._path(normalized, timeframe, year, month)
            existing = _read_candles(path, normalized, timeframe) if path.exists() else []
            merged = {candle.open_time: candle for candle in existing}
            merged.update({candle.open_time: candle for candle in items})
            ordered = [merged[key] for key in sorted(merged)]
            _write_candles(path, normalized, timeframe, ordered)

    def read(
        self,
        symbol: str,
        timeframe: Timeframe,
        start: datetime,
        end: datetime,
    ) -> Iterator[Candle]:
        if start.tzinfo is None or end.tzinfo is None:
            raise ValueError("range bounds must be timezone-aware")
        start_utc = start.astimezone(UTC)
        end_utc = end.astimezone(UTC)
        if end_utc < start_utc:
            raise ValueError("range end is before start")
        normalized = _fragment(symbol, "symbol")
        candles: list[Candle] = []
        for year, month in _months(start_utc, end_utc):
            path = self._path(normalized, timeframe, year, month)
            if not path.exists():
                continue
            candles.extend(
                candle
                for candle in _read_candles(path, normalized, timeframe)
                if candle.open_time >= start_utc and candle.close_time <= end_utc
            )
        yield from sorted(candles, key=lambda candle: candle.open_time)

    def _path(self, symbol: str, timeframe: Timeframe, year: int, month: int) -> Path:
        return (
            self.root
            / self.broker
            / symbol
            / timeframe.value
            / f"{year:04d}"
            / f"{month:02d}.parquet"
        )


def _read_candles(path: Path, symbol: str, timeframe: Timeframe) -> list[Candle]:
    table = pq.read_table(path)
    metadata = table.schema.metadata or {}
    if metadata.get(b"smart_schema_version") != str(SCHEMA_VERSION).encode():
        raise UnsupportedSchema(f"unsupported schema in {path}")
    candles: list[Candle] = []
    for row in table.to_pylist():
        if row["symbol"] != symbol or row["timeframe"] != timeframe.value:
            raise CandleStoreError(f"candle row does not match {symbol} {timeframe.value}")
        candles.append(
            Candle(
                symbol=row["symbol"],
                timeframe=Timeframe(row["timeframe"]),
                open_time=row["open_time"],
                open=Decimal(row["open"]),
                high=Decimal(row["high"]),
                low=Decimal(row["low"]),
                close=Decimal(row["close"]),
                tick_volume=int(row["tick_volume"]),
                spread=Decimal(row["spread"]) if row["spread"] is not None else None,
            )
        )
    return candles


def _write_candles(
    path: Path,
    symbol: str,
    timeframe: Timeframe,
    candles: list[Candle],
) -> None:
    rows: list[dict[str, Any]] = [
        {
            "symbol": candle.symbol,
            "timeframe": candle.timeframe.value,
            "open_time": candle.open_time,
            "open": _encode(candle.open),
            "high": _encode(candle.high),
            "low": _encode(candle.low),
            "close": _encode(candle.close),
            "tick_volume": candle.tick_volume,
            "spread": _encode(candle.spread) if candle.spread is not None else None,
        }
        for candle in candles
    ]
    table = pa.Table.from_pylist(rows, schema=SCHEMA)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.tmp")
    pq.write_table(table, temporary, compression="zstd")
    os.replace(temporary, path)


def _encode(value: Decimal) -> str:
    return format(value, "f")


def _fragment(value: str, field: str) -> str:
    normalized = value.strip().upper()
    if not _FRAGMENT.fullmatch(normalized) or normalized in {".", ".."}:
        raise ValueError(f"invalid {field}: {value}")
    return normalized


def _months(start: datetime, end: datetime) -> Iterator[tuple[int, int]]:
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        yield year, month
        month += 1
        if month > 12:
            year += 1
            month = 1
