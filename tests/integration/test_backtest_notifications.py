"""Backtest notifications: idempotency, preferences and quiet hours."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, time
from typing import Any
from uuid import uuid4

import pytest
from smart_bot.notifications import render_backtest_notification
from smart_worker.jobs.notify import (
    BacktestNotifier,
    MemoryNotificationLog,
    NotificationPreferences,
)

pytestmark = pytest.mark.integration

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
RUN_ID = uuid4()
DEEP_LINK = "https://t.me/example/app?startapp=result"


class FakeSender:
    def __init__(self) -> None:
        self.sent: list[tuple[int, str, str, str]] = []

    async def send(self, chat_id: int, text: str, button_text: str, url: str) -> None:
        self.sent.append((chat_id, text, button_text, url))


def prefs(**overrides: Any) -> NotificationPreferences:
    values: dict[str, Any] = {
        "types": {"backtest_finished": True, "backtest_failed": True},
    }
    values.update(overrides)
    return NotificationPreferences(**values)


async def notify(
    notifier: BacktestNotifier,
    *,
    status: str = "done",
    language: str = "en",
    preferences: NotificationPreferences | None = None,
    now: datetime = NOW,
) -> Any:
    return await notifier.notify(
        RUN_ID,
        1001,
        language,
        status,
        "Smart 1.0.0",
        DEEP_LINK,
        preferences or prefs(),
        now=now,
    )


def test_completion_sends_once_with_a_deep_link() -> None:
    sender = FakeSender()
    notifier = BacktestNotifier(sender, MemoryNotificationLog(), render_backtest_notification)

    first = asyncio.run(notify(notifier))
    second = asyncio.run(notify(notifier))

    assert first.action == "sent"
    assert second.action == "duplicate"
    assert len(sender.sent) == 1
    chat_id, text, button, url = sender.sent[0]
    assert chat_id == 1001
    assert "finished" in text
    assert button == "Open result"
    assert url == DEEP_LINK


def test_disabled_type_and_quiet_hours_do_not_send() -> None:
    sender = FakeSender()
    notifier = BacktestNotifier(sender, MemoryNotificationLog(), render_backtest_notification)

    suppressed = asyncio.run(
        notify(notifier, preferences=prefs(types={"backtest_finished": False}))
    )
    assert suppressed.action == "suppressed"

    quiet = asyncio.run(
        notify(
            notifier,
            preferences=prefs(
                quiet_hours_enabled=True,
                quiet_hours_start=time(22),
                quiet_hours_end=time(7),
            ),
            now=datetime(2026, 12, 6, 23, 0, tzinfo=UTC),
        )
    )
    assert quiet.action == "deferred"
    assert quiet.deliver_after == datetime(2026, 12, 7, 7, 0, tzinfo=UTC)
    assert sender.sent == []


def test_failure_and_persian_copy() -> None:
    sender = FakeSender()
    notifier = BacktestNotifier(sender, MemoryNotificationLog(), render_backtest_notification)

    result = asyncio.run(notify(notifier, status="failed", language="fa"))

    assert result.action == "sent"
    assert "ناموفق" in sender.sent[0][1]
    assert sender.sent[0][2] == "باز کردن نتیجه"
