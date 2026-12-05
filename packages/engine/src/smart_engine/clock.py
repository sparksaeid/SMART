"""Explicit engine clocks; wall time is injected, never read inside the engine."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Protocol


def _utc(value: datetime, *, field: str = "moment") -> datetime:
    if value.tzinfo is None:
        raise ValueError(f"{field} must be timezone-aware")
    return value.astimezone(UTC)


class Clock(Protocol):
    @property
    def now(self) -> datetime: ...

    def advance_to(self, moment: datetime) -> None: ...


class SimClock:
    """Deterministic clock advanced only by the simulator."""

    __slots__ = ("_now",)

    def __init__(self, start: datetime) -> None:
        self._now = _utc(start, field="start")

    @property
    def now(self) -> datetime:
        return self._now

    def advance_to(self, moment: datetime) -> None:
        target = _utc(moment)
        if target < self._now:
            raise ValueError("simulation clock cannot move backwards")
        self._now = target

    def advance(self, delta: timedelta) -> None:
        if delta < timedelta(0):
            raise ValueError("simulation clock delta must not be negative")
        self._now += delta


class LiveClock:
    """Reads an injected time source and rejects backwards movement."""

    __slots__ = ("_last", "_source")

    def __init__(self, source: Callable[[], datetime]) -> None:
        self._source = source
        self._last: datetime | None = None

    @property
    def now(self) -> datetime:
        value = _utc(self._source(), field="clock source")
        if self._last is not None and value < self._last:
            raise ValueError("live clock moved backwards")
        self._last = value
        return value

    def advance_to(self, moment: datetime) -> None:
        target = _utc(moment)
        if target < self.now:
            raise ValueError("live clock cannot be advanced into the past")
