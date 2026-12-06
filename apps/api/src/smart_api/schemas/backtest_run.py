"""Run list, status, submission and cancellation contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class BacktestSubmitResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    run_id: UUID
    status: str
    cached: bool
    cache_key: str | None
    summary: dict[str, Any] | None = None


class BacktestRunResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    status: str
    progress: int
    simulated_at: datetime | None
    summary: dict[str, Any] | None
    error: str | None
    data_version: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class BacktestRunListResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    items: list[BacktestRunResponse]
    next_cursor: str | None


class BacktestCancelResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    run_id: UUID
    status: str
    accepted: bool
