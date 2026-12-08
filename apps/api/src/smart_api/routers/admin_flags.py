"""Admin platform flags, limits and broadcast endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.auth.admin import get_admin_user
from smart_api.deps import get_session
from smart_api.models.user import User
from smart_api.schemas.admin_flags import (
    BroadcastPreviewResponse,
    BroadcastRequest,
    BroadcastResult,
    FlagsUpdate,
    PlatformFlagsResponse,
)
from smart_api.services.broadcast import preview, send
from smart_api.services.platform_flags import (
    flags_response,
    read_flags,
    update_flags,
)

router = APIRouter(prefix="/admin", tags=["admin-flags"])


@router.get("/flags", response_model=PlatformFlagsResponse)
async def get_flags(
    _admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PlatformFlagsResponse:
    return flags_response(await read_flags(session))


@router.put("/flags", response_model=PlatformFlagsResponse)
async def set_flags(
    payload: FlagsUpdate,
    request: Request,
    admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PlatformFlagsResponse:
    flags = await update_flags(
        session,
        admin_id=admin.id,
        payload=payload,
        request=request,
    )
    return flags_response(flags)


@router.post("/broadcast/preview", response_model=BroadcastPreviewResponse)
async def preview_broadcast(
    payload: BroadcastRequest,
    _admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> BroadcastPreviewResponse:
    return await preview(session, payload)


@router.post("/broadcast", response_model=BroadcastResult)
async def send_broadcast(
    payload: BroadcastRequest,
    request: Request,
    admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> BroadcastResult:
    return await send(
        session,
        admin_id=admin.id,
        payload=payload,
        request=request,
    )
