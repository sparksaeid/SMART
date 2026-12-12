"""App-level settings and about endpoints."""

from __future__ import annotations

from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, Request
from smart_core import __version__
from smart_core.errors import AppError, ErrorCode
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.audit import write_audit
from smart_api.auth.dependencies import get_current_user, get_tenant_context
from smart_api.deps import get_session
from smart_api.models.user import User
from smart_api.models.user_settings import UserSettings
from smart_api.notifications.presenters import preferences_response
from smart_api.repositories.base import TenantContext
from smart_api.repositories.settings import UserSettingsRepository
from smart_api.schemas.settings import AboutResponse, SettingsResponse, SettingsUpdate

router = APIRouter(prefix="/settings", tags=["settings"])

APP_VERSION = __version__
LEGAL = {
    "en": (
        "Smart is research and automation software, not a licensed financial advisor or "
        "broker. Trading leveraged products can lose all of your capital."
    ),
    "fa": (
        "Smart نرم‌افزار پژوهش و اتوماسیون است و مشاور مالی یا کارگزار دارای مجوز نیست. "
        "معامله‌ی محصولات اهرمی می‌تواند به از دست رفتن کل سرمایه‌ی شما منجر شود."
    ),
}


def _response(user: User, settings: UserSettings) -> SettingsResponse:
    return SettingsResponse(
        language=user.language,
        timezone=user.timezone,
        theme=user.theme,
        haptics_enabled=settings.haptics_enabled,
        number_format=settings.number_format,
        notifications=preferences_response(settings),
    )


@router.get("", response_model=SettingsResponse)
async def get_settings(
    user: Annotated[User, Depends(get_current_user)],
    tenant: Annotated[TenantContext, Depends(get_tenant_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SettingsResponse:
    settings = await UserSettingsRepository(session, tenant).get_or_create()
    return _response(user, settings)


@router.patch("", response_model=SettingsResponse)
async def update_settings(
    payload: SettingsUpdate,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    tenant: Annotated[TenantContext, Depends(get_tenant_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SettingsResponse:
    settings = await UserSettingsRepository(session, tenant).get_or_create()

    if payload.timezone is not None:
        try:
            ZoneInfo(payload.timezone)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Unknown timezone",
                status_code=422,
            ) from exc
        user.timezone = payload.timezone
    if payload.language is not None:
        user.language = payload.language
    if payload.theme is not None:
        user.theme = payload.theme
    if payload.haptics_enabled is not None:
        settings.haptics_enabled = payload.haptics_enabled
    if payload.number_format is not None:
        settings.number_format = payload.number_format

    await write_audit(
        session,
        actor_id=user.id,
        action="settings.updated",
        entity="user",
        entity_id=str(user.id),
        diff=payload.model_dump(exclude_unset=True),
        request=request,
    )
    await session.commit()
    await session.refresh(user)
    await session.refresh(settings)
    return _response(user, settings)


@router.get("/about", response_model=AboutResponse)
async def get_about(language: Literal["fa", "en"] = "en") -> AboutResponse:
    return AboutResponse(
        version=APP_VERSION,
        docs_url="https://github.com/sparksaeid/SMART",
        support_url="https://t.me/s_m_a_r_t_trader_bot",
        legal=LEGAL[language],
    )
