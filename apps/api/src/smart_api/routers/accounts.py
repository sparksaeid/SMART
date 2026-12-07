"""Broker account validation and creation endpoints."""

from __future__ import annotations

from typing import Annotated, cast

from fastapi import APIRouter, Depends, Request
from smart_core.config import Settings
from smart_core.crypto import CredentialCipher
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.auth.dependencies import get_current_user
from smart_api.deps import get_account_validator, get_session
from smart_api.models.user import User
from smart_api.schemas.account import (
    AccountCredentials,
    AccountResponse,
    AccountValidationResponse,
)
from smart_api.services.broker_accounts import (
    AccountValidator,
    RateLimitStore,
    account_response,
    create_account,
    enforce_validation_limit,
    validate_credentials,
    validation_response,
)

router = APIRouter(prefix="/accounts", tags=["accounts"])


def _settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


async def _enforce_limit(request: Request, user: User) -> None:
    settings = _settings(request)
    redis: RateLimitStore | None = getattr(request.app.state, "redis", None)
    await enforce_validation_limit(
        redis,
        user_id=user.id,
        limit=settings.account_validation_per_minute,
        window_seconds=settings.rate_limit_window_seconds,
    )


@router.post("/validate", response_model=AccountValidationResponse)
async def validate_account(
    payload: AccountCredentials,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    validator: Annotated[AccountValidator, Depends(get_account_validator)],
) -> AccountValidationResponse:
    await _enforce_limit(request, user)
    info = await validate_credentials(validator, payload)
    return validation_response(info, broker=payload.broker)


@router.post("", response_model=AccountResponse, status_code=201)
async def create_broker_account(
    payload: AccountCredentials,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    validator: Annotated[AccountValidator, Depends(get_account_validator)],
) -> AccountResponse:
    await _enforce_limit(request, user)
    settings = _settings(request)
    account = await create_account(
        session,
        user,
        payload,
        validator=validator,
        cipher=CredentialCipher.from_settings(settings),
        max_accounts=settings.max_accounts_per_user,
    )
    return account_response(account)
