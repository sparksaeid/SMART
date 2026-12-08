"""Admin instance listing, forced pause/stop and global emergency stop."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from smart_core.errors import AppError, ErrorCode
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.auth.admin import get_admin_user
from smart_api.deps import get_session
from smart_api.models.user import User
from smart_api.schemas.admin_instances import (
    AdminInstanceListResponse,
    ForceStateRequest,
    ForceStateResponse,
    GlobalStopRequest,
    GlobalStopResponse,
)
from smart_api.services.global_stop import (
    Action,
    GlobalStopError,
    force_instance_state,
    global_emergency_stop,
    list_instances,
)

router = APIRouter(prefix="/admin/instances", tags=["admin-instances"])


@router.get("", response_model=AdminInstanceListResponse)
async def search_instances(
    _admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    q: Annotated[str, Query(max_length=64)] = "",
    status: Annotated[str | None, Query(max_length=16)] = None,
    mode: Annotated[str | None, Query(max_length=8)] = None,
    paper_status: Annotated[str | None, Query(max_length=9)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AdminInstanceListResponse:
    items, total = await list_instances(
        session,
        query=q,
        status=status,
        mode=mode,
        paper_status=paper_status,
        limit=limit,
        offset=offset,
    )
    return AdminInstanceListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/{instance_id}/pause", response_model=ForceStateResponse)
async def pause_instance(
    instance_id: UUID,
    payload: ForceStateRequest,
    request: Request,
    admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ForceStateResponse:
    return await _force(
        session,
        request,
        admin,
        instance_id,
        action="pause",
        reason=payload.reason,
    )


@router.post("/{instance_id}/stop", response_model=ForceStateResponse)
async def stop_instance(
    instance_id: UUID,
    payload: ForceStateRequest,
    request: Request,
    admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ForceStateResponse:
    return await _force(
        session,
        request,
        admin,
        instance_id,
        action="stop",
        reason=payload.reason,
    )


@router.post("/emergency-stop", response_model=GlobalStopResponse)
async def emergency_stop(
    payload: GlobalStopRequest,
    request: Request,
    admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> GlobalStopResponse:
    try:
        stopped = await global_emergency_stop(
            session,
            admin_id=admin.id,
            confirmation=payload.confirmation,
            request=request,
        )
    except GlobalStopError as exc:
        raise AppError(ErrorCode.VALIDATION_ERROR, str(exc), status_code=422) from exc
    return GlobalStopResponse(stopped=stopped)


async def _force(
    session: AsyncSession,
    request: Request,
    admin: User,
    instance_id: UUID,
    *,
    action: Action,
    reason: str | None,
) -> ForceStateResponse:
    try:
        instance, changed = await force_instance_state(
            session,
            admin_id=admin.id,
            instance_id=instance_id,
            action=action,
            reason=reason,
            request=request,
        )
    except LookupError as exc:
        raise AppError(ErrorCode.NOT_FOUND, "Instance not found", status_code=404) from exc
    except GlobalStopError as exc:
        raise AppError(ErrorCode.CONFLICT, str(exc), status_code=409) from exc
    return ForceStateResponse(
        instance_id=instance.id,
        status=instance.status,
        paper_status=instance.paper_status,
        risk_pause_reason=instance.risk_pause_reason,
        changed=changed,
    )
