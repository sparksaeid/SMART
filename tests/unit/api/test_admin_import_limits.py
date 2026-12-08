"""Admin import payload caps and log-file permissions."""

from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest
from pydantic import ValidationError
from smart_api.schemas.admin_data import CsvImportRequest
from smart_api.schemas.admin_news import NewsImportRequest
from smart_core.logging import configure_logging
from smart_marketdata.types import Timeframe


def test_market_data_csv_is_capped() -> None:
    CsvImportRequest(symbol="EURUSD", timeframe=Timeframe.M15, csv="a")
    with pytest.raises(ValidationError):
        CsvImportRequest(
            symbol="EURUSD",
            timeframe=Timeframe.M15,
            csv="a" * 5_000_001,
        )


def test_news_csv_is_capped() -> None:
    NewsImportRequest(csv="a")
    with pytest.raises(ValidationError):
        NewsImportRequest(csv="a" * 1_000_001)


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions")
def test_log_sink_is_private(tmp_path: Path) -> None:
    log_dir = tmp_path / "logs"
    configure_logging("INFO", log_dir=log_dir)
    path = log_dir / "smart.jsonl"
    assert path.exists()
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
