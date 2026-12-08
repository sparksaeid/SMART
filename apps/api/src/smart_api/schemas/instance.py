"""Strategy instance request and response models."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class InstanceCreate(BaseModel):
    strategy_key: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    params: dict[str, Any]
    symbols: list[str] = Field(min_length=1, max_length=20)
    timeframe: str = Field(pattern=r"^[A-Za-z0-9]{2,8}$")
    name: str | None = Field(default=None, max_length=64)


class VersionWarningResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    message_en: str
    message_fa: str
    deprecated_at: datetime
    force_stopped_at: datetime | None


class InstanceResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    name: str
    strategy_key: str
    version: str
    params: dict[str, Any]
    symbols: list[str]
    timeframe: str
    status: str
    mode: str
    paper_status: str
    virtual_balance: Decimal
    paper_started_at: datetime | None
    created_at: datetime
    version_warning: VersionWarningResponse | None = None


class InstanceStateResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    name: str
    status: str
    mode: str
    paper_status: str
    virtual_balance: Decimal
    paper_started_at: datetime | None
    flatten_requested: bool = False


class InstanceEventResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    type: str
    message: str
    payload: dict[str, Any]
    created_at: datetime


class InstanceEventListResponse(BaseModel):
    items: list[InstanceEventResponse]


class ChecklistItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    key: str
    en: str
    fa: str


class LiveEligibilityResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    eligible: bool
    paper_days: float
    remaining_days: float
    missing_items: list[str]
    checklist_version: str
    checklist_accepted: bool
    risk_disclosure_accepted: bool
    checklist: list[ChecklistItem]


class LiveChecklistRequest(BaseModel):
    version: str = Field(min_length=1, max_length=16)
    accepted: bool


class EmergencyStopRequest(BaseModel):
    mode: Literal["pause", "flatten"]
    hold_ms: int = Field(ge=0, le=60_000)
    confirmed: bool


class UpgradeRequest(BaseModel):
    version_id: UUID
    resume_paper: bool = False


class UpgradeResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    instance_id: UUID
    version: str
    params: dict[str, Any]
    paper_status: str


class RiskDecisionResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    action: str
    reason: str
    message: str
    quantity: Decimal | None
    risk_pct: Decimal
    risk_amount: Decimal
    payload: dict[str, Any]
    created_at: datetime


class RiskDecisionListResponse(BaseModel):
    items: list[RiskDecisionResponse]


class InstanceListResponse(BaseModel):
    items: list[InstanceResponse]
