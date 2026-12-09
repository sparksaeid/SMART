"""Per-instance risk, session and news configuration endpoints."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.auth.dependencies import get_current_user
from smart_api.deps import get_session
from smart_api.models.user import User
from smart_api.schemas.instance_config import InstanceConfigResponse, InstanceConfigUpdate
from smart_api.services.instance_config import get_config, update_config

router = APIRouter(prefix="/instances", tags=["instance-config"])


@router.get("/{instance_id}/config", response_model=InstanceConfigResponse)
async def read_instance_config(
    instance_id: UUID,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> InstanceConfigResponse:
    return await get_config(session, user, instance_id)


@router.put("/{instance_id}/config", response_model=InstanceConfigResponse)
async def write_instance_config(
    instance_id: UUID,
    payload: InstanceConfigUpdate,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> InstanceConfigResponse:
    return await update_config(session, user, instance_id, payload, request)
