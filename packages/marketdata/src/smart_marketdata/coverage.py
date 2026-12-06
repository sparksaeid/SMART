"""Coverage ranges, manifest serialization and the canonical data_version."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from smart_marketdata.types import Timeframe


def _utc(value: datetime, field: str) -> datetime:
    if value.tzinfo is None:
        raise ValueError(f"{field} must be timezone-aware")
    return value.astimezone(UTC)


@dataclass(frozen=True, slots=True)
class CoverageRange:
    """Half-open UTC range [start, end)."""

    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        object.__setattr__(self, "start", _utc(self.start, "start"))
        object.__setattr__(self, "end", _utc(self.end, "end"))
        if self.end < self.start:
            raise ValueError("range end is before start")

    def covers(self, moment: datetime) -> bool:
        return self.start <= _utc(moment, "moment") < self.end


def _normalize(ranges: tuple[CoverageRange, ...]) -> tuple[CoverageRange, ...]:
    merged: list[CoverageRange] = []
    for current in sorted(ranges, key=lambda item: item.start):
        if not merged:
            merged.append(current)
            continue
        previous = merged[-1]
        if current.start <= previous.end:
            merged[-1] = CoverageRange(previous.start, max(previous.end, current.end))
        else:
            merged.append(current)
    return tuple(merged)


@dataclass(frozen=True, slots=True)
class Coverage:
    symbol: str
    timeframe: Timeframe
    ranges: tuple[CoverageRange, ...] = ()
    rows: int = 0
    last_sync: datetime | None = None
    quality_flags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        symbol = self.symbol.strip().upper()
        if not symbol:
            raise ValueError("symbol is required")
        if self.rows < 0:
            raise ValueError("rows must not be negative")
        object.__setattr__(self, "symbol", symbol)
        object.__setattr__(self, "ranges", _normalize(self.ranges))
        if self.last_sync is not None:
            object.__setattr__(self, "last_sync", _utc(self.last_sync, "last_sync"))

    def covers(self, moment: datetime) -> bool:
        return any(item.covers(moment) for item in self.ranges)

    def add(self, range: CoverageRange) -> Coverage:
        return Coverage(
            symbol=self.symbol,
            timeframe=self.timeframe,
            ranges=(*self.ranges, range),
            rows=self.rows,
            last_sync=self.last_sync,
            quality_flags=self.quality_flags,
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "timeframe": self.timeframe.value,
            "ranges": [
                {"start": item.start.isoformat(), "end": item.end.isoformat()}
                for item in self.ranges
            ],
            "rows": self.rows,
            "last_sync": self.last_sync.isoformat() if self.last_sync is not None else None,
            "quality_flags": list(self.quality_flags),
        }


@dataclass(frozen=True, slots=True)
class Manifest:
    broker: str
    entries: Mapping[str, Coverage] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "broker": self.broker,
            "entries": {key: coverage.as_dict() for key, coverage in self.entries.items()},
        }

    @property
    def data_version(self) -> str:
        return data_version(self.as_dict())


def data_version(payload: Mapping[str, Any]) -> str:
    canonical = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        default=_default,
    )
    return f"sha256:{hashlib.sha256(canonical.encode('utf-8')).hexdigest()}"


def _default(value: Any) -> str:
    if isinstance(value, datetime):
        return _utc(value, "value").isoformat()
    if isinstance(value, Timeframe):
        return value.value
    if isinstance(value, Decimal):
        return format(value, "f")
    raise TypeError(f"cannot serialize {type(value).__name__}")
