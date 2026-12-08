"""Admin platform health endpoint."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.auth.admin import get_admin_user
from smart_api.deps import get_session
from smart_api.models.user import User
from smart_api.schemas.admin_health import PlatformHealthResponse
from smart_api.services.health import platform_health

router = APIRouter(prefix="/admin", tags=["admin-health"])


@router.get("/health", response_model=PlatformHealthResponse)
async def admin_health(
    request: Request,
    _admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PlatformHealthResponse:
    return await platform_health(
        session,
        request.app.state.settings,
        request.app.state.redis,
    )
