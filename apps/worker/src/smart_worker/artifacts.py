"""Versioned backtest artifacts with a hash-verified manifest."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

import pyarrow as pa
import pyarrow.parquet as pq
from smart_engine.metrics import EquityPoint, Trade
from smart_engine.types import Side

SCHEMA_VERSION = 2
_VERSION = str(SCHEMA_VERSION).encode()
_SUPPORTED_VERSIONS = {b"1", _VERSION}

EQUITY_SCHEMA = pa.schema(
    [
        pa.field("time", pa.timestamp("us", tz="UTC"), nullable=False),
        pa.field("equity", pa.string(), nullable=False),
    ],
    metadata={b"smart_schema_version": _VERSION},
)
TRADES_SCHEMA = pa.schema(
    [
        pa.field("side", pa.string(), nullable=False),
        pa.field("entry_time", pa.timestamp("us", tz="UTC"), nullable=False),
        pa.field("exit_time", pa.timestamp("us", tz="UTC"), nullable=False),
        pa.field("pnl", pa.string(), nullable=False),
        pa.field("r_multiple", pa.string(), nullable=True),
        pa.field("symbol", pa.string(), nullable=False),
        pa.field("entry_price", pa.string(), nullable=True),
        pa.field("exit_price", pa.string(), nullable=True),
    ],
    metadata={b"smart_schema_version": _VERSION},
)


@dataclass(frozen=True, slots=True)
class ArtifactFile:
    """A written artifact with the metadata stored for verification."""

    kind: str
    path: str
    size_bytes: int
    content_hash: str


class ArtifactError(RuntimeError):
    """An artifact is missing, tampered with or uses an unknown schema."""


class ArtifactWriter:
    def __init__(
        self,
        root: str | Path,
        run_id: UUID,
        *,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self._root = Path(root)
        self._run_id = run_id
        self._now = now or (lambda: datetime.now(UTC))

    def write(
        self,
        equity: list[EquityPoint],
        trades: list[Trade],
        summary: dict[str, Any],
        *,
        retention_days: int = 30,
    ) -> dict[str, ArtifactFile]:
        if retention_days < 0:
            raise ValueError("retention_days must not be negative")
        directory = self._root / "backtests" / str(self._run_id)
        created = self._now()
        paths = {
            "equity": directory / "equity.parquet",
            "trades": directory / "trades.parquet",
            "summary": directory / "summary.json",
        }
        _write_table(paths["equity"], _equity_table(equity))
        _write_table(paths["trades"], _trades_table(trades))
        _write_json(paths["summary"], summary)

        files = {
            name: ArtifactFile(
                kind=name,
                path=path.relative_to(self._root).as_posix(),
                size_bytes=path.stat().st_size,
                content_hash=_hash(path),
            )
            for name, path in paths.items()
        }
        manifest = {
            "run_id": str(self._run_id),
            "schema_version": SCHEMA_VERSION,
            "created_at": created.isoformat(),
            "retention_until": (created + timedelta(days=retention_days)).isoformat(),
            "files": {
                name: {
                    "path": artifact.path,
                    "bytes": artifact.size_bytes,
                    "sha256": artifact.content_hash,
                }
                for name, artifact in files.items()
            },
        }
        _write_json(directory / "manifest.json", manifest)
        return files

    def verify(self) -> None:
        directory = self._root / "backtests" / str(self._run_id)
        manifest_path = directory / "manifest.json"
        if not manifest_path.exists():
            raise ArtifactError("manifest is missing")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("schema_version") != SCHEMA_VERSION:
            raise ArtifactError("unsupported manifest schema")
        files = manifest.get("files")
        if not isinstance(files, dict):
            raise ArtifactError("manifest has no files")
        for name, entry in files.items():
            path = self._root / entry["path"]
            if not path.is_file():
                raise ArtifactError(f"artifact is missing: {name}")
            if path.stat().st_size != entry["bytes"]:
                raise ArtifactError(f"artifact size changed: {name}")
            if _hash(path) != entry["sha256"]:
                raise ArtifactError(f"artifact hash changed: {name}")


def read_equity(path: str | Path) -> list[EquityPoint]:
    table = _read_table(path)
    return [
        EquityPoint(time=row["time"], equity=Decimal(row["equity"])) for row in table.to_pylist()
    ]


def read_trades(path: str | Path) -> list[Trade]:
    table = _read_table(path)
    return [
        Trade(
            side=Side(row["side"]),
            entry_time=row["entry_time"],
            exit_time=row["exit_time"],
            pnl=Decimal(row["pnl"]),
            r_multiple=Decimal(row["r_multiple"]) if row["r_multiple"] is not None else None,
            symbol=row["symbol"],
            entry_price=_decimal_or_none(row.get("entry_price")),
            exit_price=_decimal_or_none(row.get("exit_price")),
        )
        for row in table.to_pylist()
    ]


def _equity_table(equity: list[EquityPoint]) -> pa.Table:
    rows = [{"time": point.time, "equity": _encode(point.equity)} for point in equity]
    return pa.Table.from_pylist(rows, schema=EQUITY_SCHEMA)


def _trades_table(trades: list[Trade]) -> pa.Table:
    rows = [
        {
            "side": trade.side.value,
            "entry_time": trade.entry_time,
            "exit_time": trade.exit_time,
            "pnl": _encode(trade.pnl),
            "r_multiple": _encode(trade.r_multiple) if trade.r_multiple is not None else None,
            "symbol": trade.symbol,
            "entry_price": _encode(trade.entry_price) if trade.entry_price is not None else None,
            "exit_price": _encode(trade.exit_price) if trade.exit_price is not None else None,
        }
        for trade in trades
    ]
    return pa.Table.from_pylist(rows, schema=TRADES_SCHEMA)


def _read_table(path: str | Path) -> pa.Table:
    table = pq.read_table(path)
    metadata = table.schema.metadata or {}
    if metadata.get(b"smart_schema_version") not in _SUPPORTED_VERSIONS:
        raise ArtifactError(f"unsupported artifact schema: {path}")
    return table


def _write_table(path: Path, table: pa.Table) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.tmp")
    pq.write_table(table, temporary, compression="zstd")
    os.replace(temporary, path)


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    os.replace(temporary, path)


def _encode(value: Decimal) -> str:
    return format(value, "f")


def _decimal_or_none(value: str | None) -> Decimal | None:
    return Decimal(value) if value is not None else None


def _hash(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
