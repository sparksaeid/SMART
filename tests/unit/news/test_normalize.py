"""Calendar normalization: UTC, impacts, dedupe and rejection."""

from __future__ import annotations

import pytest
from smart_news.normalize import NewsSchemaError, normalize_events, normalize_feed

PAYLOAD = [
    {
        "title": "Non-Farm Payrolls",
        "currency": "usd",
        "impact": "High",
        "time": "2026-12-08T08:30:00-05:00",
        "forecast": "180K",
        "previous": "175K",
    },
    {
        "title": "CPI",
        "country": "EUR",
        "impact": "medium",
        "time": "2026-12-08T10:00:00Z",
        "actual": "2.4%",
    },
    {
        "title": "Non-Farm Payrolls",
        "currency": "USD",
        "impact": "high",
        "time": "2026-12-08T14:30:00+00:00",
    },
]


def row(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "title": "X",
        "currency": "USD",
        "impact": "high",
        "time": "2026-12-08T00:00:00Z",
    }
    values.update(overrides)
    return values


def test_events_normalize_to_utc_and_sort() -> None:
    events = normalize_events(PAYLOAD)

    assert [event.currency for event in events] == ["EUR", "USD", "USD"]
    assert events[1].time_utc.hour == 13
    assert events[1].time_utc.tzinfo is not None
    assert events[1].impact == "high"
    assert events[0].impact == "medium"
    assert events[0].actual == "2.4%"
    assert len({event.event_id for event in events}) == 3


def test_duplicate_events_keep_one_stable_id() -> None:
    row = PAYLOAD[2]
    events = normalize_events([row, dict(row)])

    assert len(events) == 1
    assert normalize_events([row]) == events
    assert normalize_feed([row]) == events


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        (row(title=None), "title"),
        (row(currency="US"), "currency"),
        (row(impact="huge"), "impact"),
        (row(time=None), "time"),
        (row(time="2026-12-08T00:00:00"), "time"),
        (row(time="tomorrow"), "time"),
    ],
)
def test_malformed_rows_are_rejected(payload: dict[str, object], field: str) -> None:
    with pytest.raises(NewsSchemaError) as caught:
        normalize_events([payload])
    assert caught.value.field == field


def test_root_must_be_a_list() -> None:
    with pytest.raises(NewsSchemaError, match="must be a list"):
        normalize_events({"title": "X"})
