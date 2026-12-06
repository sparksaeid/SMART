"""Incremental market-data sync for one broker/symbol/timeframe."""

from __future__ import annotations

import asyncio
import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from smart_marketdata.coverage import Coverage, CoverageRange, Manifest
from smart_marketdata.provider import MarketDataError, MarketDataProvider
from smart_marketdata.quality import check_candles
from smart_marketdata.store import ParquetCandleStore
from smart_marketdata.types import Candle, Timeframe

from smart_worker.jobs.locks import Lock


class SyncLocked(RuntimeError):
    """Another sync holds the broker/symbol/timeframe lock."""


class DataSyncError(RuntimeError):
    """The manifest is missing, corrupt or inconsistent."""


@dataclass(frozen=True, slots=True)
class SyncResult:
    symbol: str
    timeframe: Timeframe
    written: int
    total_rows: int
    attempts: int
    data_version: str
    quality_flags: tuple[str, ...]
    last_sync: datetime


class DataSyncJob:
    def __init__(
        self,
        *,
        provider: MarketDataProvider,
        store: ParquetCandleStore,
        lock: Lock,
        root: str | Path,
        broker: str,
        retries: int = 2,
        backoff: float = 0.0,
        lock_ttl: int = 120,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        if retries < 1:
            raise ValueError("retries must be at least 1")
        self._provider = provider
        self._store = store
        self._lock = lock
        self._root = Path(root)
        self._broker = broker.strip()
        self._retries = retries
        self._backoff = backoff
        self._lock_ttl = lock_ttl
        self._now = now or (lambda: datetime.now(UTC))

    async def run(
        self,
        symbol: str,
        timeframe: Timeframe,
        start: datetime,
        end: datetime,
    ) -> SyncResult:
        normalized = symbol.strip().upper()
        if not normalized:
            raise ValueError("symbol is required")
        start_utc, end_utc = _range(start, end)
        key = f"{normalized}:{timeframe.value}"
        lock_key = f"data-sync:{self._broker}:{key}"
        if not await self._lock.acquire(lock_key, self._lock_ttl):
            raise SyncLocked(lock_key)
        try:
            manifest = self._load_manifest(normalized, timeframe)
            entry = manifest.entries.get(key)
            last_end = max((item.end for item in entry.ranges), default=None) if entry else None
            if entry is not None and last_end is not None and last_end >= end_utc:
                return SyncResult(
                    symbol=normalized,
                    timeframe=timeframe,
                    written=0,
                    total_rows=entry.rows,
                    attempts=0,
                    data_version=manifest.data_version,
                    quality_flags=entry.quality_flags,
                    last_sync=self._now(),
                )

            fetch_start = max(start_utc, last_end) if last_end is not None else start_utc
            candles, attempts = await self._fetch(normalized, timeframe, fetch_start, end_utc)
            total_rows = entry.rows if entry is not None else 0
            flags = entry.quality_flags if entry is not None else ()
            if candles:
                await asyncio.to_thread(self._store.write, normalized, timeframe, candles)
                quality = check_candles(candles)
                flags = quality.flags
                total_rows += len(candles)
                coverage = (
                    entry.add(CoverageRange(fetch_start, end_utc))
                    if entry is not None
                    else Coverage(
                        symbol=normalized,
                        timeframe=timeframe,
                        ranges=(CoverageRange(fetch_start, end_utc),),
                    )
                )
                coverage = Coverage(
                    symbol=coverage.symbol,
                    timeframe=coverage.timeframe,
                    ranges=coverage.ranges,
                    rows=total_rows,
                    last_sync=self._now(),
                    quality_flags=flags,
                )
                manifest = Manifest(
                    broker=self._broker,
                    entries={**manifest.entries, key: coverage},
                )
                self._write_manifest(normalized, timeframe, manifest)

            self._write_health(
                normalized,
                timeframe,
                status="ok",
                rows=total_rows,
                flags=flags,
                attempts=attempts,
                data_version=manifest.data_version,
                error=None,
            )
            return SyncResult(
                symbol=normalized,
                timeframe=timeframe,
                written=len(candles),
                total_rows=total_rows,
                attempts=attempts,
                data_version=manifest.data_version,
                quality_flags=flags,
                last_sync=self._now(),
            )
        except Exception as exc:
            self._write_health(
                normalized,
                timeframe,
                status="failed",
                rows=0,
                flags=(),
                attempts=0,
                data_version="",
                error=str(exc),
            )
            raise
        finally:
            await self._lock.release(lock_key)

    async def _fetch(
        self,
        symbol: str,
        timeframe: Timeframe,
        start: datetime,
        end: datetime,
    ) -> tuple[list[Candle], int]:
        for attempt in range(1, self._retries + 1):
            try:
                candles = await self._provider.get_candles(symbol, timeframe, start, end)
                return candles, attempt
            except MarketDataError:
                if attempt >= self._retries:
                    raise
                if self._backoff > 0:
                    await asyncio.sleep(self._backoff)
        raise AssertionError("unreachable")

    def _manifest_path(self, symbol: str, timeframe: Timeframe) -> Path:
        return self._root / "manifests" / self._broker / f"{symbol}-{timeframe.value}.json"

    def _health_path(self, symbol: str, timeframe: Timeframe) -> Path:
        return self._root / "health" / self._broker / f"{symbol}-{timeframe.value}.json"

    def _load_manifest(self, symbol: str, timeframe: Timeframe) -> Manifest:
        path = self._manifest_path(symbol, timeframe)
        if not path.exists():
            return Manifest(broker=self._broker, entries={})
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if payload.get("broker") != self._broker:
                raise DataSyncError("manifest broker does not match the job")
            entries: dict[str, Coverage] = {}
            for key, raw in payload["entries"].items():
                ranges = tuple(
                    CoverageRange(
                        datetime.fromisoformat(item["start"]),
                        datetime.fromisoformat(item["end"]),
                    )
                    for item in raw["ranges"]
                )
                last_sync = (
                    datetime.fromisoformat(raw["last_sync"])
                    if raw.get("last_sync") is not None
                    else None
                )
                entries[key] = Coverage(
                    symbol=raw["symbol"],
                    timeframe=Timeframe(raw["timeframe"]),
                    ranges=ranges,
                    rows=int(raw["rows"]),
                    last_sync=last_sync,
                    quality_flags=tuple(raw.get("quality_flags", [])),
                )
            manifest = Manifest(broker=self._broker, entries=entries)
            if payload.get("data_version") != manifest.data_version:
                raise DataSyncError("manifest data_version does not match its content")
            return manifest
        except DataSyncError:
            raise
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise DataSyncError(f"invalid manifest: {exc}") from exc

    def _write_manifest(self, symbol: str, timeframe: Timeframe, manifest: Manifest) -> None:
        _write_json(
            self._manifest_path(symbol, timeframe),
            {**manifest.as_dict(), "data_version": manifest.data_version},
        )

    def _write_health(
        self,
        symbol: str,
        timeframe: Timeframe,
        *,
        status: str,
        rows: int,
        flags: tuple[str, ...],
        attempts: int,
        data_version: str,
        error: str | None,
    ) -> None:
        _write_json(
            self._health_path(symbol, timeframe),
            {
                "broker": self._broker,
                "symbol": symbol,
                "timeframe": timeframe.value,
                "status": status,
                "rows": rows,
                "quality_flags": list(flags),
                "attempts": attempts,
                "data_version": data_version,
                "error": error,
                "last_sync": self._now().isoformat(),
            },
        )


def _range(start: datetime, end: datetime) -> tuple[datetime, datetime]:
    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("range bounds must be timezone-aware")
    start_utc = start.astimezone(UTC)
    end_utc = end.astimezone(UTC)
    if end_utc < start_utc:
        raise ValueError("range end is before start")
    return start_utc, end_utc


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    os.replace(temporary, path)
