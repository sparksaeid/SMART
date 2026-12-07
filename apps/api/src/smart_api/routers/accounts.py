"""Broker account validation and creation endpoints."""

from __future__ import annotations

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from smart_brokers.errors import BrokerError
from smart_core.config import Settings
from smart_core.crypto import CredentialCipher, CryptoError
from smart_core.errors import AppError, ErrorCode
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.auth.dependencies import get_current_user
from smart_api.deps import get_account_terminator, get_account_validator, get_session
from smart_api.models.account import BrokerAccount
from smart_api.models.user import User
from smart_api.schemas.account import (
    AccountCredentials,
    AccountDetailResponse,
    AccountListResponse,
    AccountResponse,
    AccountValidationResponse,
)
from smart_api.services.broker_accounts import (
    AccountTerminator,
    AccountValidator,
    RateLimitStore,
    account_response,
    create_account,
    decrypt_credentials,
    delete_broker_account,
    enforce_validation_limit,
    snapshot_response,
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


@router.get("", response_model=AccountListResponse)
async def list_broker_accounts(
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AccountListResponse:
    rows = (
        await session.scalars(
            select(BrokerAccount)
            .where(BrokerAccount.user_id == user.id)
            .order_by(BrokerAccount.created_at.desc())
        )
    ).all()
    return AccountListResponse(items=[account_response(account) for account in rows])


@router.get("/{account_id}", response_model=AccountDetailResponse)
async def get_broker_account(
    account_id: UUID,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    validator: Annotated[AccountValidator, Depends(get_account_validator)],
) -> AccountDetailResponse:
    account = await session.scalar(
        select(BrokerAccount).where(
            BrokerAccount.id == account_id,
            BrokerAccount.user_id == user.id,
        )
    )
    if account is None:
        raise AppError(ErrorCode.NOT_FOUND, "Account not found", status_code=404)
    snapshot = None
    try:
        login, password = await decrypt_credentials(
            session,
            account,
            CredentialCipher.from_settings(_settings(request)),
        )
        info = await validator.validate(
            login=int(login),
            password=password,
            server=account.server,
        )
        snapshot = snapshot_response(info)
        account.last_sync_at = info.as_of
        account.status = "connected"
    except (BrokerError, CryptoError, ValueError):
        account.status = "error"
    await session.commit()
    return AccountDetailResponse(**account_response(account).model_dump(), snapshot=snapshot)


@router.delete("/{account_id}", status_code=204)
async def remove_broker_account(
    account_id: UUID,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    terminator: Annotated[AccountTerminator, Depends(get_account_terminator)],
) -> Response:
    await delete_broker_account(session, user, account_id, terminator=terminator)
    return Response(status_code=204)
