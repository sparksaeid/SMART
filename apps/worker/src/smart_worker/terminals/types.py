"""Terminal supervisor-facing types."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class TerminalState(StrEnum):
    RUNNING = "running"
    ERROR = "error"
    STOPPED = "stopped"


@dataclass(frozen=True, slots=True)
class TerminalSpec:
    account_id: str
    login: int
    server: str
    prefix_path: str
    bridge_port: int
    terminal_path: str = ""
    namespace: str = ""

    def __post_init__(self) -> None:
        if not self.account_id.strip():
            raise ValueError("account_id is required")
        if isinstance(self.login, bool) or not isinstance(self.login, int) or self.login <= 0:
            raise ValueError("login must be a positive integer")
        if not self.server.strip():
            raise ValueError("server is required")
        if not self.prefix_path.strip():
            raise ValueError("prefix_path is required")
        if not 1 <= self.bridge_port <= 65_535:
            raise ValueError("bridge_port must be between 1 and 65535")


@dataclass(frozen=True, slots=True)
class TerminalStatus:
    account_id: str
    state: TerminalState
    pid: int | None
    restarts: int
    last_error: str | None
    last_used: datetime
    next_restart_at: datetime | None


@dataclass(frozen=True, slots=True)
class Utilization:
    active: int
    capacity: int
    terminals: tuple[TerminalStatus, ...]

    @property
    def available(self) -> int:
        return max(0, self.capacity - self.active)
