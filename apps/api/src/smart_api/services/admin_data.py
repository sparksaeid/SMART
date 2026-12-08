"""Admin market-data coverage, quality and re-sync."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from typing import Any

from smart_core.config import Settings
from smart_marketdata.provider import MarketDataProvider
from smart_marketdata.quality import check_candles
from smart_marketdata.store import ParquetCandleStore
from smart_marketdata.types import Timeframe
from smart_worker.jobs.data_sync import DataSyncJob, SyncLocked, SyncResult

from smart_api.schemas.admin_data import (
    CoverageMapItem,
    CoverageMapResponse,
    CoverageRangeItem,
    QualityIssueItem,
    QualityReportResponse,
)

BROKER = "paper"
MAX_RESYNC_DAYS = 366


class DataAdminError(RuntimeError):
    """The admin data action cannot run."""


class _MemoryLock:
    def __init__(self) -> None:
        self._held: set[str] = set()

    async def acquire(self, key: str, ttl: int) -> bool:
        del ttl
        if key in self._held:
            return False
        self._held.add(key)
        return True

    async def release(self, key: str) -> None:
        self._held.discard(key)


_lock = _MemoryLock()


def coverage_map(settings: Settings, *, now: datetime | None = None) -> CoverageMapResponse:
    moment = now or datetime.now(UTC)
    items: list[CoverageMapItem] = []
    root = settings.data_dir / "manifests" / BROKER
    for path in sorted(root.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            data_version = str(payload["data_version"])
            for key, entry in dict(payload.get("entries", {})).items():
                symbol, timeframe = key.split(":", 1)
                items.append(
                    CoverageMapItem(
                        broker=str(payload.get("broker", BROKER)),
                        symbol=symbol,
                        timeframe=timeframe,
                        ranges=[
                            CoverageRangeItem(
                                start=datetime.fromisoformat(item["start"]),
                                end=datetime.fromisoformat(item["end"]),
                            )
                            for item in entry.get("ranges", [])
                        ],
                        rows=int(entry.get("rows", 0)),
                        quality_flags=list(entry.get("quality_flags", [])),
                        data_version=data_version,
                        last_sync=(
                            datetime.fromisoformat(entry["last_sync"])
                            if entry.get("last_sync")
                            else None
                        ),
                    )
                )
        except (KeyError, TypeError, ValueError, json.JSONDecodeError):
            continue
    return CoverageMapResponse(items=items, generated_at=moment)


def quality_report(
    settings: Settings,
    symbol: str,
    timeframe: Timeframe,
    start: datetime,
    end: datetime,
) -> QualityReportResponse:
    store = ParquetCandleStore(settings.data_dir / "candles", broker=BROKER)
    candles = list(store.read(symbol, timeframe, start, end))
    report = check_candles(candles)
    manifest = _manifest(settings, symbol, timeframe)
    return QualityReportResponse(
        symbol=symbol.strip().upper(),
        timeframe=timeframe.value,
        start=start.astimezone(UTC),
        end=end.astimezone(UTC),
        rows=len(candles),
        ok=report.ok,
        issues=[
            QualityIssueItem(
                code=issue.code.value,
                start=issue.start,
                end=issue.end,
                count=issue.count,
                detail=issue.detail,
            )
            for issue in report.issues
        ],
        data_version=manifest.get("data_version") if manifest else None,
    )


async def resync(
    settings: Settings,
    provider: MarketDataProvider,
    *,
    symbol: str,
    timeframe: Timeframe,
    start: datetime,
    end: datetime,
    now: datetime | None = None,
) -> SyncResult:
    moment = now or datetime.now(UTC)
    if end <= start:
        raise DataAdminError("end must be after start")
    if (end - start).days > MAX_RESYNC_DAYS:
        raise DataAdminError(f"re-sync range is limited to {MAX_RESYNC_DAYS} days")
    job = DataSyncJob(
        provider=provider,
        store=ParquetCandleStore(settings.data_dir / "candles", broker=BROKER),
        lock=_lock,
        root=settings.data_dir,
        broker=BROKER,
        retries=2,
        now=lambda: moment,
    )
    try:
        return await asyncio.wait_for(
            job.run(symbol, timeframe, start, end),
            timeout=120,
        )
    except SyncLocked as exc:
        raise DataAdminError("a re-sync for this symbol is already running") from exc
    except TimeoutError as exc:
        raise DataAdminError("re-sync timed out") from exc


def _manifest(
    settings: Settings,
    symbol: str,
    timeframe: Timeframe,
) -> dict[str, Any] | None:
    path = (
        settings.data_dir
        / "manifests"
        / BROKER
        / f"{symbol.strip().upper()}-{timeframe.value}.json"
    )
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, dict) else None
