"""Admin news health, manual sync and CSV import."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from smart_core.errors import AppError, ErrorCode
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.audit import write_audit
from smart_api.auth.admin import get_admin_user
from smart_api.deps import get_session
from smart_api.models.user import User
from smart_api.schemas.admin_news import (
    AdminNewsHealthResponse,
    NewsImportRequest,
    NewsImportResponse,
    NewsSyncResponse,
)
from smart_api.services.admin_news import NewsImportError, admin_health, import_csv, run_sync

router = APIRouter(prefix="/admin/news", tags=["admin-news"])


@router.get("/health", response_model=AdminNewsHealthResponse)
async def news_health(
    _admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AdminNewsHealthResponse:
    return await admin_health(session)


@router.post("/sync", response_model=NewsSyncResponse)
async def sync_news(
    request: Request,
    admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> NewsSyncResponse:
    result = await run_sync(
        request.app.state.news_provider,
        request.app.state.settings.database_url,
    )
    await write_audit(
        session,
        actor_id=admin.id,
        action="admin.news_sync",
        entity="news",
        entity_id="calendar",
        diff={
            "status": result.status,
            "inserted": result.inserted,
            "updated": result.updated,
            "unchanged": result.unchanged,
            "error": result.error,
        },
        request=request,
    )
    await session.commit()
    return NewsSyncResponse(
        status=result.status,
        inserted=result.inserted,
        updated=result.updated,
        unchanged=result.unchanged,
        event_count=result.event_count,
        last_success_at=result.last_success_at,
        error=result.error,
    )


@router.post("/import", response_model=NewsImportResponse)
async def import_news(
    payload: NewsImportRequest,
    request: Request,
    admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> NewsImportResponse:
    try:
        result = await import_csv(
            request.app.state.settings.database_url,
            payload.csv,
        )
    except NewsImportError as exc:
        raise AppError(ErrorCode.VALIDATION_ERROR, str(exc), status_code=422) from exc
    await write_audit(
        session,
        actor_id=admin.id,
        action="admin.news_import",
        entity="news",
        entity_id="calendar",
        diff={
            "inserted": result.inserted,
            "updated": result.updated,
            "unchanged": result.unchanged,
            "rows": result.rows,
        },
        request=request,
    )
    await session.commit()
    return result
