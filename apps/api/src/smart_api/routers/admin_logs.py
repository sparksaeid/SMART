"""Admin structured-log and audit-log search."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.auth.admin import get_admin_user
from smart_api.deps import get_session
from smart_api.models.user import User
from smart_api.schemas.admin_logs import AuditListResponse, LogListResponse
from smart_api.services.admin_logs import read_audit, read_logs

router = APIRouter(prefix="/admin", tags=["admin-logs"])


@router.get("/logs", response_model=LogListResponse)
async def search_logs(
    request: Request,
    _admin: Annotated[User, Depends(get_admin_user)],
    request_id: Annotated[str | None, Query(max_length=64)] = None,
    user_id: Annotated[str | None, Query(max_length=64)] = None,
    level: Annotated[str | None, Query(max_length=16)] = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> LogListResponse:
    items, total = read_logs(
        request.app.state.settings.log_dir,
        request_id=request_id,
        user_id=user_id,
        level=level,
        query=q,
        limit=limit,
        offset=offset,
    )
    return LogListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/audit", response_model=AuditListResponse)
async def search_audit(
    _admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    actor_id: UUID | None = None,
    action: Annotated[str | None, Query(max_length=64)] = None,
    entity: Annotated[str | None, Query(max_length=64)] = None,
    request_id: Annotated[str | None, Query(max_length=64)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AuditListResponse:
    items, total = await read_audit(
        session,
        actor_id=actor_id,
        action=action,
        entity=entity,
        request_id=request_id,
        limit=limit,
        offset=offset,
    )
    return AuditListResponse(items=items, total=total, limit=limit, offset=offset)
