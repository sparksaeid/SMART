"""Typed news events and deterministic normalization from calendar feeds."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

Impact = Literal["low", "medium", "high"]
IMPACTS = {"low", "medium", "high"}


class NewsSchemaError(ValueError):
    def __init__(self, field: str, message: str) -> None:
        super().__init__(f"{field}: {message}")
        self.field = field


@dataclass(frozen=True, slots=True)
class NewsEvent:
    event_id: str
    time_utc: datetime
    currency: str
    impact: Impact
    title: str
    forecast: str | None = None
    previous: str | None = None
    actual: str | None = None
    revision: int = 1


def normalize_events(payload: object) -> tuple[NewsEvent, ...]:
    if not isinstance(payload, list):
        raise NewsSchemaError("root", "calendar payload must be a list")
    events = [_event(row) for row in payload]
    unique = {event.event_id: event for event in events}
    return tuple(sorted(unique.values(), key=lambda event: (event.time_utc, event.currency)))


def _event(row: object) -> NewsEvent:
    if not isinstance(row, Mapping):
        raise NewsSchemaError("event", "event must be an object")
    title = _text(row.get("title"))
    if not title:
        raise NewsSchemaError("title", "is required")
    currency = _text(row.get("currency") or row.get("country")).upper()
    if len(currency) != 3 or not currency.isalpha():
        raise NewsSchemaError("currency", "must be a 3-letter code")
    impact = _text(row.get("impact")).lower()
    if impact not in IMPACTS:
        raise NewsSchemaError("impact", "must be low, medium or high")
    moment = _moment(row.get("time") or row.get("date"))
    event_id = hashlib.sha256(f"{currency}|{moment.isoformat()}|{title}".encode()).hexdigest()[:16]
    return NewsEvent(
        event_id=event_id,
        time_utc=moment,
        currency=currency,
        impact=impact,  # type: ignore[arg-type]
        title=title,
        forecast=_optional(row.get("forecast")),
        previous=_optional(row.get("previous")),
        actual=_optional(row.get("actual")),
        revision=int(row.get("revision", 1)),
    )


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _optional(value: Any) -> str | None:
    text = _text(value)
    return text or None


def _moment(value: Any) -> datetime:
    if isinstance(value, datetime):
        moment = value
    elif isinstance(value, str) and value.strip():
        try:
            moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise NewsSchemaError("time", "must be an ISO-8601 timestamp") from exc
    else:
        raise NewsSchemaError("time", "is required")
    if moment.tzinfo is None:
        raise NewsSchemaError("time", "must include a UTC offset")
    return moment.astimezone(UTC)


def normalize_feed(payload: Sequence[Mapping[str, Any]]) -> tuple[NewsEvent, ...]:
    return normalize_events(list(payload))
