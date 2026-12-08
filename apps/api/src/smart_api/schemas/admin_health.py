"""Admin platform health contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

HealthStatus = Literal["ok", "degraded", "down", "unknown"]


class TerminalCounts(BaseModel):
    model_config = ConfigDict(frozen=True)

    total: int
    connected: int
    error: int


class PlatformMetrics(BaseModel):
    model_config = ConfigDict(frozen=True)

    active_users: int
    active_instances: int
    paper_running: int
    running_backtests: int
    queue_depth: int | None
    backtest_failure_rate: float | None
    terminals: TerminalCounts


class HealthComponent(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    status: HealthStatus
    detail: str | None
    checked_at: datetime


class PlatformHealthResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    generated_at: datetime
    metrics: PlatformMetrics
    components: list[HealthComponent]
