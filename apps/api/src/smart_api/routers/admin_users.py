"""Admin user search, support view, suspension and limit overrides."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from smart_core.errors import AppError, ErrorCode
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.auth.admin import get_admin_user
from smart_api.deps import get_session
from smart_api.models.user import User
from smart_api.schemas.admin_users import (
    AdminUserDetail,
    AdminUserListResponse,
    LimitsResponse,
    LimitsUpdate,
    SuspendRequest,
    SuspendResponse,
)
from smart_api.services.admin_users import (
    AdminUserError,
    list_users,
    set_suspension,
    update_limits,
    user_detail,
)

router = APIRouter(prefix="/admin/users", tags=["admin-users"])


@router.get("", response_model=AdminUserListResponse)
async def search_users(
    _admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    q: Annotated[str, Query(max_length=64)] = "",
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AdminUserListResponse:
    items, total = await list_users(session, q, limit=limit, offset=offset)
    return AdminUserListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/{user_id}", response_model=AdminUserDetail)
async def get_user(
    user_id: UUID,
    request: Request,
    _admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AdminUserDetail:
    try:
        return await user_detail(session, user_id, request.app.state.settings)
    except LookupError as exc:
        raise AppError(ErrorCode.NOT_FOUND, "User not found", status_code=404) from exc


@router.post("/{user_id}/suspend", response_model=SuspendResponse)
async def suspend_user(
    user_id: UUID,
    payload: SuspendRequest,
    request: Request,
    admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SuspendResponse:
    try:
        user, changed = await set_suspension(
            session,
            admin_id=admin.id,
            user_id=user_id,
            suspended=True,
            reason=payload.reason,
            request=request,
        )
    except LookupError as exc:
        raise AppError(ErrorCode.NOT_FOUND, "User not found", status_code=404) from exc
    except AdminUserError as exc:
        raise AppError(ErrorCode.CONFLICT, str(exc), status_code=409) from exc
    return SuspendResponse(user_id=user.id, status=user.status, changed=changed)


@router.post("/{user_id}/unsuspend", response_model=SuspendResponse)
async def unsuspend_user(
    user_id: UUID,
    request: Request,
    admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SuspendResponse:
    try:
        user, changed = await set_suspension(
            session,
            admin_id=admin.id,
            user_id=user_id,
            suspended=False,
            reason=None,
            request=request,
        )
    except LookupError as exc:
        raise AppError(ErrorCode.NOT_FOUND, "User not found", status_code=404) from exc
    except AdminUserError as exc:
        raise AppError(ErrorCode.CONFLICT, str(exc), status_code=409) from exc
    return SuspendResponse(user_id=user.id, status=user.status, changed=changed)


@router.put("/{user_id}/limits", response_model=LimitsResponse)
async def set_user_limits(
    user_id: UUID,
    payload: LimitsUpdate,
    request: Request,
    admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> LimitsResponse:
    try:
        limits = await update_limits(
            session,
            admin_id=admin.id,
            user_id=user_id,
            payload=payload,
            settings=request.app.state.settings,
            request=request,
        )
    except LookupError as exc:
        raise AppError(ErrorCode.NOT_FOUND, "User not found", status_code=404) from exc
    except AdminUserError as exc:
        raise AppError(ErrorCode.CONFLICT, str(exc), status_code=409) from exc
    return LimitsResponse(limits=limits)
