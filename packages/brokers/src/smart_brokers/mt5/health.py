"""Gateway circuit breaker and health snapshot."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from smart_brokers.errors import Disconnected


class CircuitState(StrEnum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


@dataclass(frozen=True, slots=True)
class HealthSnapshot:
    state: CircuitState
    failures: int
    opened_at: datetime | None
    next_retry_at: datetime | None


class CircuitBreaker:
    def __init__(
        self,
        *,
        failure_threshold: int = 3,
        reset_timeout: timedelta = timedelta(seconds=30),
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if failure_threshold <= 0:
            raise ValueError("failure_threshold must be positive")
        if reset_timeout <= timedelta(0):
            raise ValueError("reset_timeout must be positive")
        self._threshold = failure_threshold
        self._reset_timeout = reset_timeout
        self._clock = clock or (lambda: datetime.now(UTC))
        self._state = CircuitState.CLOSED
        self._failures = 0
        self._opened_at: datetime | None = None
        self._next_retry_at: datetime | None = None

    def _now(self) -> datetime:
        value = self._clock()
        if value.tzinfo is None:
            raise ValueError("clock must return timezone-aware datetimes")
        return value.astimezone(UTC)

    def ensure_closed(self) -> None:
        if self._state is CircuitState.CLOSED:
            return
        now = self._now()
        if self._state is CircuitState.OPEN and self._next_retry_at is not None:
            if now < self._next_retry_at:
                raise Disconnected("gateway circuit breaker is open")
            self._state = CircuitState.HALF_OPEN
        if self._state is CircuitState.HALF_OPEN:
            return
        raise Disconnected("gateway circuit breaker is open")

    def record_success(self) -> None:
        self._state = CircuitState.CLOSED
        self._failures = 0
        self._opened_at = None
        self._next_retry_at = None

    def record_failure(self) -> None:
        self._failures += 1
        if self._state is CircuitState.HALF_OPEN or self._failures >= self._threshold:
            now = self._now()
            self._state = CircuitState.OPEN
            self._opened_at = now
            self._next_retry_at = now + self._reset_timeout

    @property
    def snapshot(self) -> HealthSnapshot:
        return HealthSnapshot(
            state=self._state,
            failures=self._failures,
            opened_at=self._opened_at,
            next_retry_at=self._next_retry_at,
        )
