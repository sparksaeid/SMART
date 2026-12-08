"""Admin strategy catalog, changelog, publish, deprecation and force-stop endpoints."""

from __future__ import annotations

import asyncio
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from smart_core.errors import AppError, ErrorCode
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from smart_api.auth.admin import get_admin_user
from smart_api.deps import get_session
from smart_api.models.strategy import StrategyVersion
from smart_api.models.user import User
from smart_api.schemas.admin_strategies import (
    AdminStrategyListResponse,
    ChangelogResponse,
    ChangelogUpdate,
    DeprecateRequest,
    DeprecationResponse,
    ForceStopResponse,
    PublishResponse,
)
from smart_api.services.admin_strategies import (
    AdminStrategyError,
    list_strategies,
    publish_draft,
    update_changelog,
)
from smart_api.services.deprecation import (
    DeprecationError,
    deprecate_version,
    force_stop_version,
)
from smart_api.services.strategy_verify import StrategyVerificationError

router = APIRouter(prefix="/admin/strategies", tags=["admin-strategies"])


@router.get("", response_model=AdminStrategyListResponse)
async def list_all_strategies(
    _admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AdminStrategyListResponse:
    return AdminStrategyListResponse(items=await list_strategies(session))


@router.put("/{version_id}/changelog", response_model=ChangelogResponse)
async def edit_changelog(
    version_id: UUID,
    payload: ChangelogUpdate,
    request: Request,
    admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ChangelogResponse:
    try:
        version = await update_changelog(
            session,
            version_id,
            payload,
            actor_id=admin.id,
            request=request,
        )
    except LookupError as exc:
        raise AppError(ErrorCode.NOT_FOUND, "Version not found", status_code=404) from exc
    except AdminStrategyError as exc:
        raise AppError(ErrorCode.CONFLICT, str(exc), status_code=409) from exc
    return ChangelogResponse(
        version_id=version.id,
        changelog_en=version.changelog_en,
        changelog_fa=version.changelog_fa,
    )


@router.post("/{version_id}/publish", response_model=PublishResponse)
async def publish_version(
    version_id: UUID,
    request: Request,
    admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PublishResponse:
    version = await session.scalar(
        select(StrategyVersion)
        .options(selectinload(StrategyVersion.strategy))
        .where(StrategyVersion.id == version_id)
    )
    if version is None:
        raise AppError(ErrorCode.NOT_FOUND, "Version not found", status_code=404)
    if version.status == "published":
        return PublishResponse(
            version_id=version.id,
            version=version.version,
            status=version.status,
            changed=False,
        )
    try:
        await asyncio.to_thread(
            request.app.state.strategy_verifier,
            version.strategy.key,
            version.version,
            version.content_hash,
        )
    except StrategyVerificationError as exc:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "Strategy checks failed",
            status_code=422,
            details={"reason": str(exc)[:500]},
        ) from exc
    try:
        published, changed = await publish_draft(
            session,
            version_id,
            actor_id=admin.id,
            request=request,
        )
    except LookupError as exc:
        raise AppError(ErrorCode.NOT_FOUND, "Version not found", status_code=404) from exc
    except AdminStrategyError as exc:
        raise AppError(ErrorCode.CONFLICT, str(exc), status_code=409) from exc
    return PublishResponse(
        version_id=published.id,
        version=published.version,
        status=published.status,
        changed=changed,
    )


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
