"""Admin version deprecation and force-stop endpoints."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from smart_core.errors import AppError, ErrorCode
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.auth.dependencies import get_admin_user
from smart_api.deps import get_session
from smart_api.models.user import User
from smart_api.schemas.admin_strategies import (
    DeprecateRequest,
    DeprecationResponse,
    ForceStopResponse,
)
from smart_api.services.deprecation import (
    DeprecationError,
    deprecate_version,
    force_stop_version,
)

router = APIRouter(prefix="/admin/strategies", tags=["admin-strategies"])


@router.post("/{version_id}/deprecate", response_model=DeprecationResponse)
async def deprecate(
    version_id: UUID,
    payload: DeprecateRequest,
    admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> DeprecationResponse:
    try:
        entry = await deprecate_version(
            session,
            version_id,
            message_en=payload.message_en,
            message_fa=payload.message_fa,
            actor_id=admin.id,
        )
    except LookupError as exc:
        raise AppError(ErrorCode.NOT_FOUND, "Version not found", status_code=404) from exc
    return DeprecationResponse(
        version_id=entry.version_id,
        message_en=entry.message_en,
        message_fa=entry.message_fa,
        deprecated_at=entry.deprecated_at,
        force_stopped_at=entry.force_stopped_at,
    )


@router.post("/{version_id}/force-stop", response_model=ForceStopResponse)
async def force_stop(
    version_id: UUID,
    admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ForceStopResponse:
    try:
        stopped = await force_stop_version(session, version_id, admin_id=admin.id)
    except LookupError as exc:
        raise AppError(ErrorCode.NOT_FOUND, "Version not found", status_code=404) from exc
    except DeprecationError as exc:
        raise AppError(ErrorCode.CONFLICT, str(exc), status_code=409) from exc
    return ForceStopResponse(version_id=version_id, stopped=stopped)
