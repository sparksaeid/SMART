"""Account wizard request and response models."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr


class AccountCredentials(BaseModel):
    model_config = ConfigDict(extra="forbid")

    broker: Literal["aron"] = "aron"
    server: str = Field(min_length=1, max_length=128)
    login: int = Field(gt=0, le=999_999_999)
    password: SecretStr = Field(min_length=1, max_length=128)


class AccountValidationResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    broker: str
    server: str
    login_masked: str
    currency: str
    balance: Decimal
    equity: Decimal
    margin_used: Decimal
    free_margin: Decimal
    leverage: int
    trade_allowed: bool


class AccountResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    broker: str
    server: str
    login_masked: str
    access_level: str
    mode: str
    status: str
    last_sync_at: datetime | None = None
    created_at: datetime


class AccountListResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    items: list[AccountResponse]


class AccountSnapshotResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    currency: str
    balance: Decimal
    equity: Decimal
    margin_used: Decimal
    free_margin: Decimal
    leverage: int
    trade_allowed: bool
    as_of: datetime


class AccountDetailResponse(AccountResponse):
    snapshot: AccountSnapshotResponse | None = None
