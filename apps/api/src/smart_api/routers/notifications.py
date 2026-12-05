"""Notification center, read state and per-type/quiet-hour preferences."""

from __future__ import annotations

from datetime import time
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from smart_core.errors import AppError, ErrorCode
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.auth.dependencies import get_tenant_context
from smart_api.deps import get_session
from smart_api.models.user_settings import UserSettings
from smart_api.notifications.policy import effective_types
from smart_api.notifications.service import preferences_from_settings
from smart_api.repositories.base import TenantContext
from smart_api.repositories.notifications import NotificationRepository
from smart_api.repositories.settings import UserSettingsRepository
from smart_api.schemas.notifications import (
    NotificationItem,
    NotificationListResponse,
    NotificationPreferencesResponse,
    NotificationPreferencesUpdate,
)

router = APIRouter(prefix="/notifications", tags=["notifications"])


class MarkAllReadResponse(BaseModel):
    updated: int


def _format_time(value: time | None) -> str | None:
    return value.strftime("%H:%M") if value is not None else None


def _preferences_response(settings: UserSettings) -> NotificationPreferencesResponse:
    return NotificationPreferencesResponse(
        types=effective_types(preferences_from_settings(settings)),
        quiet_hours_enabled=settings.quiet_hours_enabled,
        quiet_hours_start=_format_time(settings.quiet_hours_start),
        quiet_hours_end=_format_time(settings.quiet_hours_end),
    )


@router.get("", response_model=NotificationListResponse)
async def list_notifications(
    tenant: Annotated[TenantContext, Depends(get_tenant_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: int = Query(default=20, ge=1, le=50),
) -> NotificationListResponse:
    repository = NotificationRepository(session, tenant)
    items = await repository.list_recent(limit)
    return NotificationListResponse(
        items=[NotificationItem.model_validate(item) for item in items],
        unread_count=await repository.unread_count(),
    )


@router.post("/read-all", response_model=MarkAllReadResponse)
async def mark_all_read(
    tenant: Annotated[TenantContext, Depends(get_tenant_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> MarkAllReadResponse:
    updated = await NotificationRepository(session, tenant).mark_all_read()
    return MarkAllReadResponse(updated=updated)


@router.get("/preferences", response_model=NotificationPreferencesResponse)
async def get_preferences(
    tenant: Annotated[TenantContext, Depends(get_tenant_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> NotificationPreferencesResponse:
    settings = await UserSettingsRepository(session, tenant).get_or_create()
    return _preferences_response(settings)


@router.patch("/preferences", response_model=NotificationPreferencesResponse)
async def update_preferences(
    payload: NotificationPreferencesUpdate,
    tenant: Annotated[TenantContext, Depends(get_tenant_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> NotificationPreferencesResponse:
    settings = await UserSettingsRepository(session, tenant).get_or_create()

    if payload.types is not None:
        merged = dict(settings.notification_types or {})
        merged.update({key.value: value for key, value in payload.types.items()})
        settings.notification_types = merged
    if payload.quiet_hours_enabled is not None:
        settings.quiet_hours_enabled = payload.quiet_hours_enabled
    if payload.quiet_hours_start is not None:
        settings.quiet_hours_start = payload.quiet_hours_start
    if payload.quiet_hours_end is not None:
        settings.quiet_hours_end = payload.quiet_hours_end

    if settings.quiet_hours_enabled:
        if settings.quiet_hours_start is None or settings.quiet_hours_end is None:
            await session.rollback()
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Quiet hours require a start and end time",
                status_code=422,
            )
        if settings.quiet_hours_start == settings.quiet_hours_end:
            await session.rollback()
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Quiet hours start and end must differ",
                status_code=422,
            )

    await session.commit()
    await session.refresh(settings)
    return _preferences_response(settings)


@router.post("/{notification_id}/read", response_model=NotificationItem)
async def mark_notification_read(
    notification_id: UUID,
    tenant: Annotated[TenantContext, Depends(get_tenant_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> NotificationItem:
    notification = await NotificationRepository(session, tenant).mark_read(notification_id)
    if notification is None:
        raise AppError(ErrorCode.NOT_FOUND, "Notification not found", status_code=404)
    return NotificationItem.model_validate(notification)
