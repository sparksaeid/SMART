"""Backtest completion notification policy and delivery."""

# shortcut: mirrors the quiet-hours math in smart_api.notifications.policy; P8 unifies
# both into smart_core and adds the bot dispatcher that drains due notifications.
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from typing import Literal, Protocol
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

NotificationAction = Literal["sent", "suppressed", "deferred", "duplicate"]


class Rendered(Protocol):
    @property
    def text(self) -> str: ...

    @property
    def button_text(self) -> str: ...

    @property
    def url(self) -> str: ...


class NotificationSender(Protocol):
    async def send(
        self,
        chat_id: int,
        text: str,
        button_text: str,
        url: str,
    ) -> None: ...


class NotificationLog(Protocol):
    def claim(self, key: str) -> bool: ...


class MemoryNotificationLog:
    def __init__(self) -> None:
        self._claimed: set[str] = set()

    def claim(self, key: str) -> bool:
        if key in self._claimed:
            return False
        self._claimed.add(key)
        return True


@dataclass(frozen=True, slots=True)
class NotificationPreferences:
    types: Mapping[str, bool]
    quiet_hours_enabled: bool = False
    quiet_hours_start: time | None = None
    quiet_hours_end: time | None = None
    timezone: str = "UTC"


@dataclass(frozen=True, slots=True)
class NotifyResult:
    action: NotificationAction
    deliver_after: datetime | None = None


def decide_notification(
    preferences: NotificationPreferences,
    notification_type: str,
    now: datetime,
) -> NotifyResult:
    """Pure delivery decision shared by paper/backtest notification writers."""
    if not preferences.types.get(notification_type, True):
        return NotifyResult("suppressed")
    if _inside_quiet_hours(preferences, now):
        return NotifyResult("deferred", _next_quiet_end(preferences, now))
    return NotifyResult("sent")


class BacktestNotifier:
    def __init__(
        self,
        sender: NotificationSender,
        log: NotificationLog,
        renderer: Callable[[str, str, str, str], Rendered],
    ) -> None:
        self._sender = sender
        self._log = log
        self._renderer = renderer

    async def notify(
        self,
        run_id: UUID,
        chat_id: int,
        language: str,
        status: str,
        name: str,
        deep_link: str,
        preferences: NotificationPreferences,
        *,
        now: datetime,
    ) -> NotifyResult:
        notification_type = "backtest_finished" if status == "done" else "backtest_failed"
        decision = decide_notification(preferences, notification_type, now)
        if decision.action != "sent":
            return decision

        if not self._log.claim(f"backtest:{run_id}:{status}"):
            return NotifyResult("duplicate")

        rendered = self._renderer(language, status, name, deep_link)
        await self._sender.send(
            chat_id,
            rendered.text,
            rendered.button_text,
            rendered.url,
        )
        return NotifyResult("sent")


def _inside_quiet_hours(preferences: NotificationPreferences, now: datetime) -> bool:
    if (
        not preferences.quiet_hours_enabled
        or preferences.quiet_hours_start is None
        or preferences.quiet_hours_end is None
    ):
        return False
    local = now.astimezone(_zone(preferences.timezone))
    start = preferences.quiet_hours_start
    end = preferences.quiet_hours_end
    if start == end:
        return False
    if start < end:
        return start <= local.time() < end
    return local.time() >= start or local.time() < end


def _next_quiet_end(preferences: NotificationPreferences, now: datetime) -> datetime:
    zone = _zone(preferences.timezone)
    local = now.astimezone(zone)
    end = preferences.quiet_hours_end
    assert end is not None
    candidate = datetime.combine(local.date(), end, tzinfo=zone)
    start = preferences.quiet_hours_start
    if start is not None and local.time() >= start and end < start:
        candidate += timedelta(days=1)
    return candidate.astimezone(UTC)


def _zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")
