"""Coverage lookup from persisted sync manifests."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from smart_marketdata.coverage import Coverage, CoverageRange, Manifest
from smart_marketdata.types import Timeframe


class CoverageLookupError(RuntimeError):
    """The persisted coverage manifest is missing or inconsistent."""


@dataclass(frozen=True, slots=True)
class CoverageDecision:
    symbol: str
    timeframe: Timeframe
    start: datetime
    end: datetime
    covered: bool
    data_version: str | None
    available_start: datetime | None
    available_end: datetime | None
    quality_flags: tuple[str, ...]


class CoverageService:
    def __init__(self, root: str | Path, *, broker: str = "paper") -> None:
        self._root = Path(root)
        self._broker = broker.strip()

    def check(
        self,
        symbol: str,
        timeframe: Timeframe,
        start: datetime,
        end: datetime,
    ) -> CoverageDecision:
        start_utc, end_utc = _range(start, end)
        normalized = symbol.strip().upper()
        if not normalized:
            raise ValueError("symbol is required")
        manifest = self._load_manifest(normalized, timeframe)
        coverage = manifest.entries.get(f"{normalized}:{timeframe.value}")
        if coverage is None:
            return CoverageDecision(
                symbol=normalized,
                timeframe=timeframe,
                start=start_utc,
                end=end_utc,
                covered=False,
                data_version=None,
                available_start=None,
                available_end=None,
                quality_flags=(),
            )

        covered = any(item.start <= start_utc and item.end >= end_utc for item in coverage.ranges)
        overlaps = [
            item for item in coverage.ranges if item.end > start_utc and item.start < end_utc
        ]
        if covered:
            available_start: datetime | None = start_utc
            available_end: datetime | None = end_utc
        elif overlaps:
            available_start = max(start_utc, min(item.start for item in overlaps))
            available_end = min(end_utc, max(item.end for item in overlaps))
        else:
            available_start = available_end = None
        return CoverageDecision(
            symbol=normalized,
            timeframe=timeframe,
            start=start_utc,
            end=end_utc,
            covered=covered,
            data_version=manifest.data_version if covered else None,
            available_start=available_start,
            available_end=available_end,
            quality_flags=coverage.quality_flags,
        )

    def _load_manifest(self, symbol: str, timeframe: Timeframe) -> Manifest:
        path = self._root / "manifests" / self._broker / f"{symbol}-{timeframe.value}.json"
        if not path.exists():
            return Manifest(broker=self._broker, entries={})
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if payload.get("broker") != self._broker:
                raise CoverageLookupError("manifest broker does not match")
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
                raise CoverageLookupError("manifest data_version does not match")
            return manifest
        except CoverageLookupError:
            raise
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise CoverageLookupError(f"invalid manifest: {exc}") from exc


def _range(start: datetime, end: datetime) -> tuple[datetime, datetime]:
    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("range bounds must be timezone-aware")
    start_utc = start.astimezone(UTC)
    end_utc = end.astimezone(UTC)
    if end_utc < start_utc:
        raise ValueError("range end is before start")
    return start_utc, end_utc
