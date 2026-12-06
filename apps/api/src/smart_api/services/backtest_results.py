"""Read versioned backtest artifacts from the local artifact root."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from math import ceil
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from smart_core.config import Settings

SCHEMA_VERSION = 2
_SCHEMA_VERSION_METADATA = str(SCHEMA_VERSION).encode()
_SUPPORTED_VERSIONS = {b"1", _SCHEMA_VERSION_METADATA}


class BacktestArtifactError(RuntimeError):
    """An artifact is missing, outside the root or uses an unknown schema."""


@dataclass(frozen=True, slots=True)
class EquityPoint:
    time: datetime
    equity: Decimal


@dataclass(frozen=True, slots=True)
class Trade:
    side: str
    entry_time: datetime
    exit_time: datetime
    pnl: Decimal
    r_multiple: Decimal | None
    symbol: str
    entry_price: Decimal | None = None
    exit_price: Decimal | None = None


def artifact_root(settings: Settings) -> Path:
    return settings.data_dir / "artifacts"


def resolve_artifact(root: Path, relative: str) -> Path:
    resolved_root = root.resolve()
    candidate = (resolved_root / relative).resolve()
    if not candidate.is_relative_to(resolved_root) or not candidate.is_file():
        raise BacktestArtifactError(f"artifact is unavailable: {relative}")
    return candidate


def read_equity(path: Path) -> list[EquityPoint]:
    table = _read_table(path)
    return [
        EquityPoint(time=row["time"], equity=Decimal(row["equity"])) for row in table.to_pylist()
    ]


def read_trades(path: Path) -> list[Trade]:
    table = _read_table(path)
    return [
        Trade(
            side=row["side"],
            entry_time=row["entry_time"],
            exit_time=row["exit_time"],
            pnl=Decimal(row["pnl"]),
            r_multiple=(Decimal(row["r_multiple"]) if row["r_multiple"] is not None else None),
            symbol=row["symbol"],
            entry_price=_decimal_or_none(row.get("entry_price")),
            exit_price=_decimal_or_none(row.get("exit_price")),
        )
        for row in table.to_pylist()
    ]


def downsample(
    points: Sequence[EquityPoint],
    max_points: int,
) -> tuple[list[EquityPoint], int]:
    if max_points < 2:
        raise ValueError("max_points must be at least 2")
    if len(points) <= max_points:
        return list(points), 1
    stride = ceil(len(points) / max_points)
    sampled = list(points[::stride])
    if sampled[-1] is not points[-1]:
        sampled.append(points[-1])
    return sampled, stride


def count_rows(path: Path) -> int:
    _check_schema(pq.read_schema(path))
    return int(pq.read_metadata(path).num_rows)


def _read_table(path: Path) -> pa.Table:
    table = pq.read_table(path)
    _check_schema(table.schema)
    return table


def _check_schema(schema: pa.Schema) -> None:
    metadata = schema.metadata or {}
    if metadata.get(b"smart_schema_version") not in _SUPPORTED_VERSIONS:
        raise BacktestArtifactError("unsupported artifact schema")


def _decimal_or_none(value: str | None) -> Decimal | None:
    return Decimal(value) if value is not None else None
