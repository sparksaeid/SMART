"""Versioned backtest artifact round-trip, manifest and tamper checks."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pyarrow.parquet as pq
import pytest
from smart_engine.metrics import EquityPoint, Trade
from smart_engine.types import Side
from smart_worker.artifacts import (
    SCHEMA_VERSION,
    ArtifactError,
    ArtifactWriter,
    read_equity,
    read_trades,
)

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)


def equity() -> list[EquityPoint]:
    return [
        EquityPoint(NOW, Decimal("1000")),
        EquityPoint(NOW + timedelta(hours=1), Decimal("1010.5")),
    ]


def trades() -> list[Trade]:
    return [
        Trade(
            Side.BUY,
            NOW,
            NOW + timedelta(minutes=30),
            Decimal("10.5"),
            Decimal("1.5"),
            "EURUSD",
            Decimal("1.1000"),
            Decimal("1.1007"),
        ),
        Trade(
            Side.SELL,
            NOW + timedelta(hours=1),
            NOW + timedelta(hours=2),
            Decimal("-2"),
            symbol="EURUSD",
            entry_price=Decimal("1.1010"),
            exit_price=Decimal("1.1012"),
        ),
    ]


def test_artifacts_round_trip_and_manifest_verifies(tmp_path: Path) -> None:
    run_id = uuid4()
    writer = ArtifactWriter(tmp_path, run_id, now=lambda: NOW)
    paths = writer.write(equity(), trades(), {"net": "8.5"}, retention_days=30)

    assert read_equity(tmp_path / paths["equity"].path) == equity()
    assert read_trades(tmp_path / paths["trades"].path) == trades()
    manifest = json.loads(
        (tmp_path / "backtests" / str(run_id) / "manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["schema_version"] == SCHEMA_VERSION
    assert manifest["retention_until"] == (NOW + timedelta(days=30)).isoformat()
    assert manifest["files"]["trades"]["sha256"].startswith("sha256:")
    writer.verify()


def test_missing_and_tampered_files_fail_verification(tmp_path: Path) -> None:
    run_id = uuid4()
    writer = ArtifactWriter(tmp_path, run_id, now=lambda: NOW)
    paths = writer.write(equity(), trades(), {"net": "8.5"})
    writer.verify()

    (tmp_path / paths["trades"].path).unlink()
    with pytest.raises(ArtifactError, match="missing"):
        writer.verify()

    second = uuid4()
    second_writer = ArtifactWriter(tmp_path, second, now=lambda: NOW)
    second_paths = second_writer.write(equity(), trades(), {"net": "8.5"})
    (tmp_path / second_paths["summary"].path).write_text("{}", encoding="utf-8")
    with pytest.raises(ArtifactError, match="size"):
        second_writer.verify()


def test_unknown_artifact_schema_is_rejected(tmp_path: Path) -> None:
    writer = ArtifactWriter(tmp_path, uuid4(), now=lambda: NOW)
    paths = writer.write(equity(), trades(), {})
    path = tmp_path / paths["equity"].path
    table = pq.read_table(path)
    metadata = dict(table.schema.metadata or {})
    metadata[b"smart_schema_version"] = b"99"
    pq.write_table(table.replace_schema_metadata(metadata), path)

    with pytest.raises(ArtifactError, match="schema"):
        read_equity(path)
    with pytest.raises(ValueError, match="retention"):
        ArtifactWriter(tmp_path, uuid4()).write([], [], {}, retention_days=-1)


def test_missing_manifest_is_rejected(tmp_path: Path) -> None:
    writer = ArtifactWriter(tmp_path / "empty", uuid4(), now=lambda: NOW)
    with pytest.raises(ArtifactError, match="manifest"):
        writer.verify()
