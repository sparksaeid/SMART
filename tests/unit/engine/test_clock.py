"""Explicit clock tests, including gaps, weekends and injected live time."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pytest
from smart_engine.clock import LiveClock, SimClock

START = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
NAIVE = datetime(2026, 12, 5, 12, 0, tzinfo=UTC).replace(tzinfo=None)


def test_sim_clock_normalizes_to_utc_and_advances() -> None:
    clock = SimClock(datetime(2026, 12, 5, 15, 30, tzinfo=timezone(timedelta(hours=3, minutes=30))))
    assert clock.now == START
    clock.advance_to(START + timedelta(hours=1))
    assert clock.now == START + timedelta(hours=1)
    clock.advance(timedelta(minutes=30))
    assert clock.now == START + timedelta(hours=1, minutes=30)


def test_sim_clock_rejects_backwards_and_naive_time() -> None:
    clock = SimClock(START)
    with pytest.raises(ValueError):
        clock.advance_to(START - timedelta(seconds=1))
    with pytest.raises(ValueError):
        clock.advance_to(NAIVE + timedelta(hours=1))
    with pytest.raises(ValueError):
        clock.advance(timedelta(seconds=-1))
    with pytest.raises(ValueError):
        SimClock(NAIVE)


def test_sim_clock_can_jump_weekends_and_gaps() -> None:
    friday = datetime(2026, 12, 4, 21, 0, tzinfo=UTC)
    monday = datetime(2026, 12, 7, 0, 0, tzinfo=UTC)
    clock = SimClock(friday)
    clock.advance_to(monday)
    assert clock.now == monday
    assert clock.now.weekday() == 0


def test_live_clock_uses_injected_source_without_wall_time() -> None:
    moments = iter(
        [
            datetime(2026, 12, 5, 15, 30, tzinfo=timezone(timedelta(hours=3, minutes=30))),
            datetime(2026, 12, 5, 12, 1, tzinfo=UTC),
        ]
    )
    clock = LiveClock(lambda: next(moments))
    assert clock.now == START
    assert clock.now == START + timedelta(minutes=1)


def test_live_clock_rejects_naive_and_backwards_sources() -> None:
    clock = LiveClock(lambda: NAIVE)
    with pytest.raises(ValueError):
        _ = clock.now

    values = iter(
        [
            START + timedelta(minutes=1),
            START,
        ]
    )
    backwards = LiveClock(lambda: next(values))
    assert backwards.now == START + timedelta(minutes=1)
    with pytest.raises(ValueError):
        _ = backwards.now


def test_live_clock_advance_to_cannot_move_to_past() -> None:
    clock = LiveClock(lambda: START)
    with pytest.raises(ValueError):
        clock.advance_to(START - timedelta(seconds=1))
    clock.advance_to(START + timedelta(minutes=5))
    assert clock.now == START
