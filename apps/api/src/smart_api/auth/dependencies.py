"""Authenticated-user and tenant dependencies."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from smart_core.config import Settings
from smart_core.errors import AppError, ErrorCode
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.auth.jwt import TokenError, decode_access_token
from smart_api.deps import get_session
from smart_api.models.user import User
from smart_api.repositories.base import TenantContext

bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> User:
    settings: Settings = request.app.state.settings
    if credentials is None:
        raise AppError(ErrorCode.UNAUTHORIZED, "Authentication required", status_code=401)

    try:
        claims = decode_access_token(
            credentials.credentials,
            settings.jwt_secret.get_secret_value(),
        )
    except TokenError as exc:
        raise AppError(
            ErrorCode.UNAUTHORIZED,
            "Invalid or expired token",
            status_code=401,
            details={"reason": exc.code},
        ) from exc

    try:
        user_id = UUID(claims.subject)
    except ValueError as exc:
        raise AppError(
            ErrorCode.UNAUTHORIZED,
            "Invalid token subject",
            status_code=401,
        ) from exc

    user = await session.get(User, user_id)
    if user is None:
        raise AppError(ErrorCode.UNAUTHORIZED, "Authentication required", status_code=401)
    if user.status != "active" or user.deleted_at is not None:
        raise AppError(ErrorCode.FORBIDDEN, "Account is not active", status_code=403)
    return user


def get_tenant_context(
    user: Annotated[User, Depends(get_current_user)],
) -> TenantContext:
    return TenantContext(user_id=user.id)


async def get_admin_user(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    if user.role != "admin":
        raise AppError(ErrorCode.FORBIDDEN, "Admin access required", status_code=403)
    return user
