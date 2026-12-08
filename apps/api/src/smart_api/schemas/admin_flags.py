"""Admin platform flags and broadcast contracts."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PlatformFlagsResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    live_trading_enabled: bool
    risk_max_risk_percent: Decimal
    risk_max_total_open_percent: Decimal
    risk_max_daily_loss_percent: Decimal
    backtest_max_concurrent: int
    backtest_max_years: int
    backtest_daily_quota: int
    updated_at: datetime | None
    updated_by: UUID | None


class FlagsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    live_trading_enabled: bool | None = None
    risk_max_risk_percent: Decimal | None = Field(default=None, gt=0, le=100)
    risk_max_total_open_percent: Decimal | None = Field(default=None, gt=0, le=100)
    risk_max_daily_loss_percent: Decimal | None = Field(default=None, gt=0, le=100)
    backtest_max_concurrent: int | None = Field(default=None, ge=1, le=20)
    backtest_max_years: int | None = Field(default=None, ge=1, le=10)
    backtest_daily_quota: int | None = Field(default=None, ge=0, le=1000)

    @model_validator(mode="after")
    def _some_change(self) -> FlagsUpdate:
        if all(value is None for value in self.model_dump().values()):
            raise ValueError("at least one flag must be provided")
        return self


Target = Literal["all", "ids"]


class BroadcastRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    target: Target = "all"
    user_ids: list[UUID] | None = None
    title_en: str = Field(min_length=1, max_length=200)
    title_fa: str = Field(min_length=1, max_length=200)
    body_en: str = Field(min_length=1, max_length=2000)
    body_fa: str = Field(min_length=1, max_length=2000)

    @model_validator(mode="after")
    def _targets(self) -> BroadcastRequest:
        if self.target == "ids" and not self.user_ids:
            raise ValueError("user_ids are required when target is ids")
        return self


class BroadcastRecipient(BaseModel):
    model_config = ConfigDict(frozen=True)

    user_id: UUID
    telegram_id: int
    username: str | None
    language: str


class BroadcastPreviewResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    targeted: int
    sample: list[BroadcastRecipient]
    title_en: str
    title_fa: str
    body_en: str
    body_fa: str


class BroadcastResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    targeted: int
    queued: int
    deferred: int
    suppressed: int
