"""Terminal lifecycle, capacity, health, restart and idle-stop policy."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from smart_brokers.errors import BrokerError, CapacityError

from smart_worker.terminals.launcher import TerminalLauncher, TerminalProcess
from smart_worker.terminals.types import (
    TerminalSpec,
    TerminalState,
    TerminalStatus,
    Utilization,
)


@dataclass(slots=True)
class _Terminal:
    spec: TerminalSpec
    process: TerminalProcess
    state: TerminalState
    restarts: int
    last_error: str | None
    last_used: datetime
    next_restart_at: datetime | None


class TerminalSupervisor:
    def __init__(
        self,
        launcher: TerminalLauncher,
        *,
        max_active: int = 3,
        idle_timeout: timedelta = timedelta(minutes=30),
        restart_base: timedelta = timedelta(seconds=5),
        restart_max: timedelta = timedelta(minutes=5),
        stop_timeout: float = 10.0,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if isinstance(max_active, bool) or max_active <= 0:
            raise ValueError("max_active must be a positive integer")
        if idle_timeout <= timedelta(0):
            raise ValueError("idle_timeout must be positive")
        if restart_base <= timedelta(0) or restart_max < restart_base:
            raise ValueError("restart backoff bounds are invalid")
        if stop_timeout <= 0:
            raise ValueError("stop_timeout must be positive")
        self._launcher = launcher
        self._max_active = max_active
        self._idle_timeout = idle_timeout
        self._restart_base = restart_base
        self._restart_max = restart_max
        self._stop_timeout = stop_timeout
        self._clock = clock or (lambda: datetime.now(UTC))
        self._terminals: dict[str, _Terminal] = {}

    def _now(self) -> datetime:
        value = self._clock()
        if value.tzinfo is None:
            raise ValueError("clock must return timezone-aware datetimes")
        return value.astimezone(UTC)

    def _backoff(self, restarts: int) -> timedelta:
        seconds = self._restart_base.total_seconds() * (2 ** max(0, restarts - 1))
        return timedelta(seconds=min(seconds, self._restart_max.total_seconds()))

    def _status(self, record: _Terminal) -> TerminalStatus:
        return TerminalStatus(
            account_id=record.spec.account_id,
            state=record.state,
            pid=record.process.pid,
            restarts=record.restarts,
            last_error=record.last_error,
            last_used=record.last_used,
            next_restart_at=record.next_restart_at,
        )

    def _remove(self, record: _Terminal) -> None:
        self._terminals.pop(record.spec.account_id, None)
        with suppress(Exception):
            self._launcher.stop(record.process, timeout=self._stop_timeout)
        record.state = TerminalState.STOPPED

    def start(self, spec: TerminalSpec) -> TerminalStatus:
        now = self._now()
        existing = self._terminals.get(spec.account_id)
        if existing is not None and existing.process.poll() is None:
            existing.state = TerminalState.RUNNING
            existing.last_error = None
            existing.last_used = now
            return self._status(existing)
        if existing is not None:
            self._remove(existing)
        if len(self._terminals) >= self._max_active:
            raise CapacityError(
                f"terminal capacity is full ({self._max_active} active); "
                "stop an account before adding another"
            )
        try:
            process = self._launcher.start(spec)
        except Exception as exc:
            raise BrokerError(f"terminal failed to start: {exc}") from exc
        record = _Terminal(
            spec=spec,
            process=process,
            state=TerminalState.RUNNING,
            restarts=0,
            last_error=None,
            last_used=now,
            next_restart_at=None,
        )
        self._terminals[spec.account_id] = record
        return self._status(record)

    def stop(self, account_id: str) -> bool:
        record = self._terminals.get(account_id)
        if record is None:
            return False
        self._remove(record)
        return True

    def restart(self, account_id: str) -> TerminalStatus | None:
        record = self._terminals.get(account_id)
        if record is None:
            return None
        spec = record.spec
        self._remove(record)
        return self.start(spec)

    def touch(self, account_id: str) -> None:
        record = self._terminals.get(account_id)
        if record is not None:
            record.last_used = self._now()

    def health_check(self, account_id: str) -> TerminalStatus | None:
        record = self._terminals.get(account_id)
        if record is None:
            return None
        now = self._now()
        if record.process.poll() is None:
            record.state = TerminalState.RUNNING
            record.last_error = None
            return self._status(record)
        record.state = TerminalState.ERROR
        record.last_error = f"terminal exited with code {record.process.poll()}"
        if record.next_restart_at is not None and now < record.next_restart_at:
            return self._status(record)
        record.restarts += 1
        record.next_restart_at = now + self._backoff(record.restarts)
        try:
            record.process = self._launcher.start(record.spec)
        except Exception as exc:
            record.last_error = f"restart failed: {exc}"
            return self._status(record)
        record.state = TerminalState.RUNNING
        record.last_error = None
        record.last_used = now
        return self._status(record)

    def health_check_all(self) -> tuple[TerminalStatus, ...]:
        return tuple(
            status
            for account_id in tuple(self._terminals)
            if (status := self.health_check(account_id)) is not None
        )

    def stop_idle(self) -> tuple[str, ...]:
        now = self._now()
        stopped: list[str] = []
        for account_id, record in list(self._terminals.items()):
            if (
                record.state is TerminalState.RUNNING
                and now - record.last_used >= self._idle_timeout
            ):
                self.stop(account_id)
                stopped.append(account_id)
        return tuple(stopped)

    def snapshot(self) -> Utilization:
        statuses = tuple(
            self._status(record)
            for record in sorted(self._terminals.values(), key=lambda item: item.spec.account_id)
        )
        return Utilization(
            active=len(statuses),
            capacity=self._max_active,
            terminals=statuses,
        )

    def shutdown(self) -> None:
        for account_id in tuple(self._terminals):
            self.stop(account_id)
