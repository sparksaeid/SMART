"""Backtest concurrency, period and daily quota decisions."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from smart_api.models.user import User
from smart_api.services.backtest_limits import (
    LimitDecision,
    LimitPolicy,
    evaluate_limits,
    policy_for_user,
    policy_from_settings,
)
from smart_core.config import Settings

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
START = datetime(2025, 1, 1, tzinfo=UTC)
POLICY = LimitPolicy(max_concurrent=2, max_years=5, daily_quota=30)


def evaluate(
    *,
    active_runs: int = 1,
    runs_today: int = 0,
    start: datetime = START,
    end: datetime = START + timedelta(days=365),
    now: datetime = NOW,
    policy: LimitPolicy = POLICY,
) -> LimitDecision:
    return evaluate_limits(
        active_runs=active_runs,
        runs_today=runs_today,
        start=start,
        end=end,
        now=now,
        policy=policy,
    )


def test_allow_and_concurrency_queue_or_reject() -> None:
    assert evaluate().action == "allow"
    assert evaluate().allowed is True

    rejected = evaluate(active_runs=2)
    assert rejected.action == "reject"
    assert rejected.reason == "concurrency_limit"
    assert rejected.allowed is False

    queued = evaluate(
        active_runs=2,
        policy=LimitPolicy(overflow="queue"),
    )
    assert queued.action == "queue"
    assert queued.allowed is True


def test_period_and_daily_quota_are_enforced() -> None:
    too_long = evaluate(end=START + timedelta(days=365 * 6))
    assert too_long.reason == "period_limit"

    quota = evaluate(runs_today=30)
    assert quota.reason == "daily_quota"


def test_policy_comes_from_settings_and_user_override() -> None:
    settings = Settings(
        jwt_secret="s" * 32,
        backtest_max_concurrent_per_user=3,
        backtest_max_years=2,
        backtest_daily_quota=7,
        backtest_overflow_policy="queue",
    )
    policy = policy_from_settings(settings)
    assert policy == LimitPolicy(max_concurrent=3, max_years=2, daily_quota=7, overflow="queue")

    user = User(id=uuid4(), telegram_id=1, username="admin", role="admin")
    override = LimitPolicy(max_concurrent=10, max_years=10, daily_quota=100)
    assert policy_for_user(user, settings, {user.id: override}) == override
    assert policy_for_user(user, settings) == policy


def test_invalid_ranges_are_rejected() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        naive = datetime(2026, 1, 1)  # noqa: DTZ001 - intentional naive test
        evaluate(start=naive)
    with pytest.raises(ValueError, match="after start"):
        evaluate(end=START)
