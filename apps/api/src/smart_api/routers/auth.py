"""Telegram authentication endpoint."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from smart_core.config import Settings
from smart_core.errors import AppError, ErrorCode
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from smart_api.auth.jwt import create_access_token
from smart_api.auth.telegram import InitDataError, verify_init_data
from smart_api.repositories.users import UserRepository

router = APIRouter(prefix="/auth", tags=["auth"])


class TelegramAuthRequest(BaseModel):
    init_data: str = Field(min_length=1, max_length=8_192)


class AuthUser(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    telegram_id: int
    username: str | None
    language: str
    timezone: str
    theme: str
    role: str
    plan: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 - OAuth token type, not a secret
    expires_in: int
    user: AuthUser


async def _session(request: Request) -> AsyncIterator[AsyncSession]:
    factory: async_sessionmaker[AsyncSession] = request.app.state.session_factory
    async with factory() as session:
        yield session


@router.post("/telegram", response_model=TokenResponse)
async def telegram_auth(
    payload: TelegramAuthRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(_session)],
) -> TokenResponse:
    settings: Settings = request.app.state.settings
    try:
        identity = verify_init_data(
            payload.init_data,
            settings.telegram_bot_token.get_secret_value(),
            settings.initdata_max_age_seconds,
        )
    except InitDataError as exc:
        raise AppError(
            ErrorCode.UNAUTHORIZED,
            "Invalid Telegram authentication data",
            status_code=401,
            details={"reason": exc.code},
        ) from exc

    user = await UserRepository(session).upsert_telegram_user(identity, settings.admin_ids)
    if user.status != "active" or user.deleted_at is not None:
        raise AppError(ErrorCode.FORBIDDEN, "Account is not active", status_code=403)

    token = create_access_token(
        user.id,
        settings.jwt_secret.get_secret_value(),
        settings.jwt_ttl_minutes,
    )
    return TokenResponse(
        access_token=token,
        expires_in=settings.jwt_ttl_minutes * 60,
        user=AuthUser.model_validate(user),
    )
