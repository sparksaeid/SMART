"""Admin user search, support view and limit contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

Overflow = Literal["reject", "queue"]


class AdminUserSummary(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    telegram_id: int
    username: str | None
    language: str
    status: str
    role: str
    plan: str
    created_at: datetime


class AdminUserListResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    items: list[AdminUserSummary]
    total: int
    limit: int
    offset: int


class AdminLimits(BaseModel):
    model_config = ConfigDict(frozen=True)

    max_concurrent: int
    max_years: int
    daily_quota: int
    overflow: Overflow
    is_override: bool


class AdminInstanceSummary(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    name: str
    strategy_key: str
    version: str
    status: str
    mode: str
    paper_status: str
    symbols: list[str]
    timeframe: str
    created_at: datetime


class AdminBacktestSummary(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    status: str
    created_at: datetime
    finished_at: datetime | None


class AdminUserDetail(AdminUserSummary):
    timezone: str
    risk_ack_at: datetime | None
    deleted_at: datetime | None
    limits: AdminLimits
    instances: list[AdminInstanceSummary]
    backtest_count: int
    recent_backtests: list[AdminBacktestSummary]


class SuspendRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    reason: str | None = Field(default=None, max_length=200)


class SuspendResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    user_id: UUID
    status: str
    changed: bool


class LimitsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    max_concurrent: int | None = Field(default=None, ge=1, le=20)
    max_years: int | None = Field(default=None, ge=1, le=10)
    daily_quota: int | None = Field(default=None, ge=0, le=1000)
    overflow: Overflow | None = None

    @model_validator(mode="after")
    def _some_change(self) -> LimitsUpdate:
        if all(
            value is None
            for value in (
                self.max_concurrent,
                self.max_years,
                self.daily_quota,
                self.overflow,
            )
        ):
            raise ValueError("at least one limit must be provided")
        return self


class LimitsResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    limits: AdminLimits
