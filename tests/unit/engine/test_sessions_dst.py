"""DST transitions, midnight splitting and session presets."""

from __future__ import annotations

from datetime import UTC, datetime, time

import pytest
from smart_engine.sessions import (
    SessionConfig,
    SessionGate,
    SessionReason,
    SessionWindow,
    next_boundary,
    session_preset,
    split_window,
)


def at(year: int, month: int, day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=UTC)


def offset_hours(moment: datetime) -> float:
    offset = moment.utcoffset()
    assert offset is not None
    return offset.total_seconds() / 3600


def test_new_york_window_follows_dst_offsets() -> None:
    gate = SessionGate(
        SessionConfig(
            "America/New_York",
            {day: (SessionWindow(time(9), time(17)),) for day in range(5)},
        )
    )

    winter = gate.evaluate(at(2026, 1, 5, 14, 0))
    summer = gate.evaluate(at(2026, 3, 9, 13, 0))
    before = gate.evaluate(at(2026, 3, 9, 12, 59))

    assert winter.is_open is True
    assert offset_hours(winter.local_time) == -5
    assert summer.is_open is True
    assert offset_hours(summer.local_time) == -4
    assert before.is_open is False


def test_cross_midnight_window_and_close_action() -> None:
    gate = SessionGate(
        SessionConfig(
            "UTC",
            {0: (SessionWindow(time(22), time(2), close_positions=True),)},
        )
    )

    assert gate.evaluate(at(2026, 12, 7, 23, 30)).is_open is True
    assert gate.evaluate(at(2026, 12, 8, 1, 30)).is_open is True
    closed = gate.evaluate(at(2026, 12, 8, 2, 0), previous=at(2026, 12, 8, 1, 59))
    assert closed.is_open is False
    assert closed.force_close is True
    assert closed.reason is SessionReason.OUTSIDE_WINDOW


def test_close_flag_only_fires_when_a_position_window_ends() -> None:
    gate = SessionGate(
        SessionConfig("UTC", {0: (SessionWindow(time(8), time(12), close_positions=True),)})
    )

    assert gate.evaluate(at(2026, 12, 7, 12, 0), previous=at(2026, 12, 7, 11, 59)).force_close
    assert not gate.evaluate(at(2026, 12, 7, 12, 0), previous=at(2026, 12, 7, 12, 0)).force_close


def test_friday_late_and_sunday_open_toggles() -> None:
    friday = SessionGate(
        SessionConfig(
            "UTC",
            {day: (SessionWindow(time(0), time(0)),) for day in range(5)},
            avoid_friday_late=True,
            friday_close=time(20),
        )
    )
    assert friday.evaluate(at(2026, 12, 11, 19, 59)).is_open is True
    late = friday.evaluate(at(2026, 12, 11, 20, 0))
    assert late.is_open is False
    assert late.reason is SessionReason.FRIDAY_LATE

    sunday = SessionGate(
        SessionConfig(
            "UTC",
            {6: (SessionWindow(time(22), time(0)),)},
            avoid_sunday_open=True,
            sunday_open=time(22),
        )
    )
    assert sunday.evaluate(at(2026, 12, 13, 21, 0)).reason is SessionReason.SUNDAY_OPEN
    assert sunday.evaluate(at(2026, 12, 13, 22, 0)).is_open is True


def test_24x5_full_day_windows_and_presets() -> None:
    gate = SessionGate(session_preset("24x5"))

    assert gate.evaluate(at(2026, 12, 7, 0, 0)).is_open is True
    assert gate.evaluate(at(2026, 12, 11, 23, 59)).is_open is True
    assert gate.evaluate(at(2026, 12, 12, 0, 1)).is_open is False
    assert session_preset("london").timezone == "Europe/London"
    assert session_preset("new_york").timezone == "America/New_York"
    with pytest.raises(ValueError, match="unknown session preset"):
        session_preset("mars")


def test_invalid_timezone_and_split_window() -> None:
    with pytest.raises(ValueError, match="invalid IANA timezone"):
        SessionConfig("Not/AZone", {})

    pieces = split_window(SessionWindow(time(22), time(2), True), 0)
    assert [(part.start, part.end) for part in pieces] == [(time(22), time(0)), (time(0), time(2))]
    assert all(part.close_positions for part in pieces)


def test_window_validation_and_same_day_split() -> None:
    with pytest.raises(ValueError, match="must be times"):
        SessionWindow("09:00", time(17))  # type: ignore[arg-type]

    same_day = SessionWindow(time(9), time(17))
    assert split_window(same_day, 3) == (same_day,)


def test_early_close_reasons_carry_force_close_from_previous_window() -> None:
    gate = SessionGate(
        SessionConfig(
            "UTC",
            {4: (SessionWindow(time(0), time(0), close_positions=True),)},
            avoid_friday_late=True,
            friday_close=time(20),
        )
    )
    late = gate.evaluate(at(2026, 12, 11, 20, 0), previous=at(2026, 12, 11, 19, 59))
    assert late.reason is SessionReason.FRIDAY_LATE
    assert late.force_close is True
    assert gate.evaluate(at(2026, 12, 11, 20, 0)).force_close is False


def test_all_presets_and_next_boundary() -> None:
    assert session_preset("tokyo").timezone == "Asia/Tokyo"
    assert session_preset("overlap").timezone == "Europe/London"

    boundary = next_boundary(session_preset("24x5"), at(2026, 12, 11, 19, 59))
    assert boundary == at(2026, 12, 12, 0, 0)

    always_open = SessionConfig(
        "UTC", {day: (SessionWindow(time(0), time(0)),) for day in range(7)}
    )
    assert next_boundary(always_open, at(2026, 12, 11, 19, 59)) is None
