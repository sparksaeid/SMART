"""DST-safe per-weekday trading sessions shared by backtest, paper and live."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, time, timedelta
from enum import StrEnum
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class SessionReason(StrEnum):
    OPEN = "open"
    OUTSIDE_WINDOW = "outside_window"
    FRIDAY_LATE = "friday_late"
    SUNDAY_OPEN = "sunday_open"


@dataclass(frozen=True, slots=True)
class SessionWindow:
    start: time
    end: time
    close_positions: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.start, time) or not isinstance(self.end, time):
            raise ValueError("session window start/end must be times")

    @property
    def full_day(self) -> bool:
        return self.start == self.end

    @property
    def crosses_midnight(self) -> bool:
        return not self.full_day and self.end < self.start


@dataclass(frozen=True, slots=True)
class SessionConfig:
    timezone: str = "UTC"
    windows: Mapping[int, Sequence[SessionWindow]] = field(default_factory=dict)
    avoid_friday_late: bool = False
    friday_close: time = time(20, 0)
    avoid_sunday_open: bool = False
    sunday_open: time = time(22, 0)

    def __post_init__(self) -> None:
        try:
            ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"invalid IANA timezone: {self.timezone}") from exc
        normalized = {
            int(day): tuple(windows)
            for day, windows in (self.windows or {}).items()
            if 0 <= int(day) <= 6 and windows
        }
        object.__setattr__(self, "windows", normalized)

    def for_day(self, weekday: int) -> tuple[SessionWindow, ...]:
        return tuple(self.windows.get(weekday, ()))

    def to_dict(self) -> dict[str, object]:
        return {
            "timezone": self.timezone,
            "windows": {
                str(day): [
                    {
                        "start": window.start.isoformat(timespec="minutes"),
                        "end": window.end.isoformat(timespec="minutes"),
                        "close_positions": window.close_positions,
                    }
                    for window in windows
                ]
                for day, windows in sorted(self.windows.items())
            },
            "avoid_friday_late": self.avoid_friday_late,
            "friday_close": self.friday_close.isoformat(timespec="minutes"),
            "avoid_sunday_open": self.avoid_sunday_open,
            "sunday_open": self.sunday_open.isoformat(timespec="minutes"),
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> SessionConfig:
        windows: dict[int, tuple[SessionWindow, ...]] = {}
        raw_windows = data.get("windows") or {}
        if isinstance(raw_windows, dict):
            for day, entries in raw_windows.items():
                windows[int(day)] = tuple(
                    SessionWindow(
                        time.fromisoformat(str(item["start"])),
                        time.fromisoformat(str(item["end"])),
                        bool(item.get("close_positions", False)),
                    )
                    for item in entries
                )
        return cls(
            timezone=str(data.get("timezone", "UTC")),
            windows=windows,
            avoid_friday_late=bool(data.get("avoid_friday_late", False)),
            friday_close=time.fromisoformat(str(data.get("friday_close", "20:00"))),
            avoid_sunday_open=bool(data.get("avoid_sunday_open", False)),
            sunday_open=time.fromisoformat(str(data.get("sunday_open", "22:00"))),
        )


@dataclass(frozen=True, slots=True)
class SessionState:
    is_open: bool
    force_close: bool
    reason: SessionReason
    local_time: datetime


class SessionGate:
    def __init__(self, config: SessionConfig) -> None:
        self.config = config
        self.zone = ZoneInfo(config.timezone)

    def evaluate(
        self,
        now: datetime,
        *,
        previous: datetime | None = None,
    ) -> SessionState:
        moment = now.astimezone(UTC)
        local = moment.astimezone(self.zone)
        if (
            local.weekday() == 4
            and self.config.avoid_friday_late
            and local.time() >= self.config.friday_close
        ):
            return self._result(False, SessionReason.FRIDAY_LATE, local, previous)
        if (
            local.weekday() == 6
            and self.config.avoid_sunday_open
            and local.time() < self.config.sunday_open
        ):
            return self._result(False, SessionReason.SUNDAY_OPEN, local, previous)

        window = self._window(local)
        if window is not None:
            return SessionState(True, False, SessionReason.OPEN, local)

        force_close = False
        if previous is not None:
            before = previous.astimezone(self.zone)
            prior = self._window(before)
            force_close = bool(prior and prior.close_positions)
        return SessionState(False, force_close, SessionReason.OUTSIDE_WINDOW, local)

    def _result(
        self,
        is_open: bool,
        reason: SessionReason,
        local: datetime,
        previous: datetime | None,
    ) -> SessionState:
        force_close = False
        if not is_open and previous is not None:
            before = previous.astimezone(self.zone)
            prior = self._window(before)
            force_close = bool(prior and prior.close_positions)
        return SessionState(is_open, force_close, reason, local)

    def _window(self, local: datetime) -> SessionWindow | None:
        current = local.time()
        weekday = local.weekday()
        for window in self.config.for_day(weekday):
            if window.full_day:
                return window
            if not window.crosses_midnight and window.start <= current < window.end:
                return window
            if window.crosses_midnight and current >= window.start:
                return window
        previous_day = (weekday - 1) % 7
        for window in self.config.for_day(previous_day):
            if window.crosses_midnight and current < window.end:
                return window
        return None


def _window(start: str, end: str, close: bool = False) -> SessionWindow:
    return SessionWindow(time.fromisoformat(start), time.fromisoformat(end), close)


def tokyo() -> SessionConfig:
    return SessionConfig("Asia/Tokyo", {day: (_window("09:00", "18:00"),) for day in range(5)})


def london() -> SessionConfig:
    return SessionConfig("Europe/London", {day: (_window("08:00", "17:00"),) for day in range(5)})


def new_york() -> SessionConfig:
    return SessionConfig(
        "America/New_York",
        {day: (_window("08:00", "17:00"),) for day in range(5)},
    )


def overlap() -> SessionConfig:
    windows = {day: (_window("13:00", "16:00"),) for day in range(5)}
    return SessionConfig("Europe/London", windows)


def twenty_four_five() -> SessionConfig:
    return SessionConfig("UTC", {day: (_window("00:00", "00:00"),) for day in range(5)})


PRESETS = {
    "tokyo": tokyo,
    "london": london,
    "new_york": new_york,
    "overlap": overlap,
    "24x5": twenty_four_five,
}


def session_preset(name: str) -> SessionConfig:
    try:
        return PRESETS[name]()
    except KeyError as exc:
        raise ValueError(f"unknown session preset: {name}") from exc


def split_window(window: SessionWindow, day: int) -> tuple[SessionWindow, ...]:
    """Split a cross-midnight window into same-day pieces for timelines."""
    del day
    if not window.crosses_midnight:
        return (window,)
    return (
        SessionWindow(window.start, time(0, 0), window.close_positions),
        SessionWindow(time(0, 0), window.end, window.close_positions),
    )


def next_boundary(config: SessionConfig, now: datetime) -> datetime | None:
    gate = SessionGate(config)
    moment = now.astimezone(UTC)
    for minutes in range(1, 8 * 24 * 60):
        candidate = moment + timedelta(minutes=minutes)
        if gate.evaluate(candidate).is_open != gate.evaluate(moment).is_open:
            return candidate
    return None
