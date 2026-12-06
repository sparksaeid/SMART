"""Read persisted sync health and coverage for the admin surface."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from smart_core.config import Settings

from smart_api.schemas.admin_data import DataHealthItem


def health_items(settings: Settings) -> list[DataHealthItem]:
    root = settings.data_dir
    items: list[DataHealthItem] = []
    for path in sorted((root / "health").glob("*/*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            broker = str(payload["broker"])
            symbol = str(payload["symbol"])
            timeframe = str(payload["timeframe"])
            coverage_start, coverage_end, data_version = _coverage(root, broker, symbol, timeframe)
            items.append(
                DataHealthItem(
                    broker=broker,
                    symbol=symbol,
                    timeframe=timeframe,
                    status=str(payload["status"]),
                    last_sync=_optional_datetime(payload.get("last_sync")),
                    rows=int(payload.get("rows", 0)),
                    coverage_start=coverage_start,
                    coverage_end=coverage_end,
                    quality_flags=list(payload.get("quality_flags", [])),
                    error=payload.get("error"),
                    data_version=data_version,
                )
            )
        except (KeyError, TypeError, ValueError, json.JSONDecodeError):
            continue
    return items


def _coverage(
    root: Path, broker: str, symbol: str, timeframe: str
) -> tuple[datetime | None, datetime | None, str | None]:
    path = root / "manifests" / broker / f"{symbol}-{timeframe}.json"
    if not path.exists():
        return None, None, None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        entry = payload["entries"][f"{symbol}:{timeframe}"]
        ranges = entry["ranges"]
        if not ranges:
            return None, None, payload.get("data_version")
        starts = [datetime.fromisoformat(item["start"]) for item in ranges]
        ends = [datetime.fromisoformat(item["end"]) for item in ranges]
        return min(starts), max(ends), payload.get("data_version")
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        return None, None, None


def _optional_datetime(value: object) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    return datetime.fromisoformat(value)
