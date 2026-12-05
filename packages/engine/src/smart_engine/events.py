"""Typed, ordered event stream for recorders and live publishers."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from types import MappingProxyType
from typing import Any


class EventType(StrEnum):
    BAR = "bar"
    SIGNAL = "signal"
    ORDER = "order"
    FILL = "fill"
    EQUITY = "equity"
    RISK = "risk"


@dataclass(frozen=True, slots=True)
class Event:
    event_id: str
    event_type: EventType
    occurred_at: datetime
    sequence: int
    payload: Mapping[str, Any]

    def __post_init__(self) -> None:
        if not self.event_id:
            raise ValueError("event_id is required")
        if self.occurred_at.tzinfo is None:
            raise ValueError("occurred_at must be timezone-aware")
        if self.sequence < 0:
            raise ValueError("sequence must not be negative")
        object.__setattr__(self, "occurred_at", self.occurred_at.astimezone(UTC))
        object.__setattr__(self, "payload", MappingProxyType(dict(self.payload)))


class EventStream:
    def __init__(self) -> None:
        self._events: list[Event] = []
        self._sequence = 0

    @property
    def events(self) -> tuple[Event, ...]:
        return tuple(self._events)

    def emit(
        self,
        event_type: EventType,
        *,
        at: datetime,
        payload: Mapping[str, Any] | None = None,
    ) -> Event:
        event = Event(
            event_id=f"evt-{self._sequence:06d}",
            event_type=event_type,
            occurred_at=at,
            sequence=self._sequence,
            payload=payload or {},
        )
        self._events.append(event)
        self._sequence += 1
        return event
