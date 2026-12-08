"""Delivery policy tests for notification suppression and quiet hours."""

from __future__ import annotations

from datetime import UTC, datetime, time

from smart_api.notifications.policy import (
    NotificationPreferences,
    decide_delivery,
    default_preferences,
    effective_types,
)
from smart_api.notifications.types import NotificationType
from smart_bot.notifications import render_paper_notification


def preferences(
    *,
    types: dict[str, bool] | None = None,
    quiet: bool = False,
    start: time | None = None,
    end: time | None = None,
) -> NotificationPreferences:
    return NotificationPreferences(
        types=types or {},
        quiet_hours_enabled=quiet,
        quiet_hours_start=start,
        quiet_hours_end=end,
    )


def test_defaults_enable_every_type_and_deliver() -> None:
    defaults = default_preferences()
    assert len(effective_types(defaults)) == len(NotificationType)
    assert all(effective_types(defaults).values())

    decision = decide_delivery(
        NotificationType.POSITION_OPENED,
        defaults,
        datetime(2026, 12, 5, 12, 0, tzinfo=UTC),
        "UTC",
    )
    assert decision.action == "deliver"
    assert decision.deliver_after is None


def test_disabled_type_is_suppressed() -> None:
    prefs = preferences(types={NotificationType.POSITION_OPENED.value: False})
    decision = decide_delivery(
        NotificationType.POSITION_OPENED,
        prefs,
        datetime(2026, 12, 5, 12, 0, tzinfo=UTC),
        "UTC",
    )
    assert decision.action == "suppress"

    other = decide_delivery(
        NotificationType.POSITION_CLOSED,
        prefs,
        datetime(2026, 12, 5, 12, 0, tzinfo=UTC),
        "UTC",
    )
    assert other.action == "deliver"


def test_quiet_hours_defer_until_local_end() -> None:
    prefs = preferences(quiet=True, start=time(22, 0), end=time(7, 0))
    decision = decide_delivery(
        NotificationType.POSITION_OPENED,
        prefs,
        datetime(2026, 12, 5, 20, 0, tzinfo=UTC),
        "Asia/Tehran",
    )
    assert decision.action == "defer"
    assert decision.deliver_after == datetime(2026, 12, 6, 3, 30, tzinfo=UTC)


def test_cross_midnight_quiet_hours_end_today() -> None:
    prefs = preferences(quiet=True, start=time(22, 0), end=time(7, 0))
    decision = decide_delivery(
        NotificationType.POSITION_CLOSED,
        prefs,
        datetime(2026, 12, 5, 22, 30, tzinfo=UTC),
        "Asia/Tehran",
    )
    assert decision.action == "defer"
    assert decision.deliver_after == datetime(2026, 12, 6, 3, 30, tzinfo=UTC)


def test_critical_type_bypasses_quiet_hours() -> None:
    prefs = preferences(quiet=True, start=time(22, 0), end=time(7, 0))
    decision = decide_delivery(
        NotificationType.RISK_GUARD_TRIGGERED,
        prefs,
        datetime(2026, 12, 5, 20, 0, tzinfo=UTC),
        "Asia/Tehran",
    )
    assert decision.action == "deliver"


def test_outside_quiet_hours_delivers() -> None:
    prefs = preferences(quiet=True, start=time(22, 0), end=time(7, 0))
    decision = decide_delivery(
        NotificationType.POSITION_OPENED,
        prefs,
        datetime(2026, 12, 5, 8, 0, tzinfo=UTC),
        "Asia/Tehran",
    )
    assert decision.action == "deliver"


def test_equal_start_and_end_is_not_quiet() -> None:
    prefs = preferences(quiet=True, start=time(22, 0), end=time(22, 0))
    decision = decide_delivery(
        NotificationType.POSITION_OPENED,
        prefs,
        datetime(2026, 12, 5, 20, 0, tzinfo=UTC),
        "UTC",
    )
    assert decision.action == "deliver"


def test_quiet_hours_without_times_delivers() -> None:
    prefs = preferences(quiet=True)
    decision = decide_delivery(
        NotificationType.POSITION_OPENED,
        prefs,
        datetime(2026, 12, 5, 20, 0, tzinfo=UTC),
        "UTC",
    )
    assert decision.action == "deliver"


def test_invalid_timezone_falls_back_to_utc() -> None:
    prefs = preferences(quiet=True, start=time(22, 0), end=time(7, 0))
    decision = decide_delivery(
        NotificationType.POSITION_OPENED,
        prefs,
        datetime(2026, 12, 5, 23, 0, tzinfo=UTC),
        "Not/AZone",
    )
    assert decision.action == "defer"
    assert decision.deliver_after == datetime(2026, 12, 6, 7, 0, tzinfo=UTC)


def test_paper_notification_copy_localizes_positions_and_states() -> None:
    opened = render_paper_notification(
        "en",
        "position_opened",
        "Smart EURUSD",
        "https://app",
        symbol="EURUSD",
        side="buy",
        volume="0.10",
        price="1.1000",
    )
    assert "Paper position opened" in opened.text
    assert "EURUSD" in opened.text
    assert opened.button_text == "Open instance"

    closed = render_paper_notification(
        "fa",
        "position_closed",
        "Smart EURUSD",
        "https://app",
        symbol="EURUSD",
        price="1.1100",
        profit="10.00",
    )
    assert "پوزیشن آزمایشی بسته شد" in closed.text
    assert "10.00" in closed.text
    assert closed.button_text == "باز کردن اجرا"

    stopped = render_paper_notification("fa", "instance_stopped", "Smart", "https://app")
    assert "پایان یافت" in stopped.text

    forced = render_paper_notification("en", "version_force_stopped", "Smart", "https://app")
    assert "Paused by an administrator" in forced.text
    assert "force-stopped" in forced.text
