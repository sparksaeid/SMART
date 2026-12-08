"""Admin maintenance mode toggle."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from smart_core.errors import AppError, ErrorCode
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.auth.admin import get_admin_user
from smart_api.deps import get_session
from smart_api.models.user import User
from smart_api.schemas.admin_instances import MaintenanceResponse, MaintenanceUpdate
from smart_api.services.maintenance import (
    MaintenanceError,
    read_maintenance,
    set_maintenance,
)

router = APIRouter(prefix="/admin", tags=["admin-maintenance"])


@router.get("/maintenance", response_model=MaintenanceResponse)
async def get_maintenance(
    request: Request,
    _admin: Annotated[User, Depends(get_admin_user)],
) -> MaintenanceResponse:
    return await read_maintenance(request.app.state.redis)


@router.put("/maintenance", response_model=MaintenanceResponse)
async def update_maintenance(
    payload: MaintenanceUpdate,
    request: Request,
    admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> MaintenanceResponse:
    try:
        return await set_maintenance(
            session,
            request.app.state.redis,
            admin_id=admin.id,
            payload=payload,
            request=request,
        )
    except MaintenanceError as exc:
        raise AppError(ErrorCode.VALIDATION_ERROR, str(exc), status_code=422) from exc
