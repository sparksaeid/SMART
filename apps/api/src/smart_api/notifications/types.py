"""Notification types and the safety-critical subset that bypasses quiet hours."""

from __future__ import annotations

from enum import StrEnum


class NotificationType(StrEnum):
    BACKTEST_FINISHED = "backtest_finished"
    BACKTEST_FAILED = "backtest_failed"
    POSITION_OPENED = "position_opened"
    POSITION_CLOSED = "position_closed"
    RISK_GUARD_TRIGGERED = "risk_guard_triggered"
    INSTANCE_PAUSED = "instance_paused"
    INSTANCE_STOPPED = "instance_stopped"
    VERSION_FORCE_STOPPED = "version_force_stopped"
    PLATFORM_EMERGENCY_STOP = "platform_emergency_stop"
    CONNECTION_LOST = "connection_lost"
    CONNECTION_RESTORED = "connection_restored"
    NEWS_PROTECTION = "news_protection"
    STRATEGY_VERSION_AVAILABLE = "strategy_version_available"
    ADMIN_BROADCAST = "admin_broadcast"


ALL_TYPES: tuple[NotificationType, ...] = tuple(NotificationType)
CRITICAL_TYPES: frozenset[NotificationType] = frozenset(
    {
        NotificationType.RISK_GUARD_TRIGGERED,
        NotificationType.INSTANCE_STOPPED,
        NotificationType.VERSION_FORCE_STOPPED,
        NotificationType.PLATFORM_EMERGENCY_STOP,
        NotificationType.CONNECTION_LOST,
    }
)
