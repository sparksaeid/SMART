"""Telegram authentication endpoint."""

from __future__ import annotations

from typing import Annotated, Literal
from urllib.parse import parse_qsl

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from smart_core.config import Settings
from smart_core.errors import AppError, ErrorCode
from smart_core.logging import get_logger
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.audit import write_audit
from smart_api.auth.jwt import create_access_token
from smart_api.auth.telegram import InitDataError, verify_init_data
from smart_api.deps import get_session
from smart_api.repositories.users import UserRepository
from smart_api.schemas.user import AuthUser

router = APIRouter(prefix="/auth", tags=["auth"])
logger = get_logger(__name__)


class TelegramAuthRequest(BaseModel):
    init_data: str = Field(min_length=1, max_length=8_192)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 - OAuth token type, not a secret
    expires_in: int
    user: AuthUser


@router.post("/telegram", response_model=TokenResponse)
async def telegram_auth(
    payload: TelegramAuthRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TokenResponse:
    settings: Settings = request.app.state.settings
    try:
        identity = verify_init_data(
            payload.init_data,
            settings.telegram_bot_token.get_secret_value(),
            settings.initdata_max_age_seconds,
        )
    except InitDataError as exc:
        fields = sorted({key for key, _ in parse_qsl(payload.init_data, keep_blank_values=True)})
        logger.warning("initdata_invalid", reason=exc.code, fields=fields)
        raise AppError(
            ErrorCode.UNAUTHORIZED,
            "Invalid Telegram authentication data",
            status_code=401,
            details={"reason": exc.code},
        ) from exc

    user = await UserRepository(session).upsert_telegram_user(identity, settings.admin_ids)
    if user.status != "active" or user.deleted_at is not None:
        raise AppError(ErrorCode.FORBIDDEN, "Account is not active", status_code=403)

    await write_audit(
        session,
        actor_id=user.id,
        action="auth.login",
        entity="user",
        entity_id=str(user.id),
        diff={"telegram_id": user.telegram_id},
        request=request,
    )
    await session.commit()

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
