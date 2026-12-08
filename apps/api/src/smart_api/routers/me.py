"""Current-user profile, data export and account deletion."""

from __future__ import annotations

import json
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.audit import write_audit
from smart_api.auth.dependencies import get_current_user
from smart_api.deps import get_session
from smart_api.models.user import User
from smart_api.schemas.user import AuthUser
from smart_api.services.account import delete_account, export_csv, export_data

router = APIRouter(prefix="/me", tags=["me"])


class ExportRequest(BaseModel):
    format: Literal["json", "csv"] = "json"


class DeleteAccountRequest(BaseModel):
    confirm: Literal["DELETE"]


@router.get("", response_model=AuthUser)
async def get_me(
    user: Annotated[User, Depends(get_current_user)],
) -> AuthUser:
    return AuthUser.model_validate(user)


@router.post("/export")
async def export_me(
    payload: ExportRequest,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    data = await export_data(session, user)
    await write_audit(
        session,
        actor_id=user.id,
        action="account.exported",
        entity="user",
        entity_id=str(user.id),
        diff={"format": payload.format},
        request=request,
    )
    await session.commit()
    if payload.format == "csv":
        return Response(
            content=export_csv(data),
            media_type="application/zip",
            headers={"Content-Disposition": 'attachment; filename="smart-export.zip"'},
        )
    return Response(
        content=json.dumps(data, ensure_ascii=False, default=str, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="smart-export.json"'},
    )


@router.delete("", status_code=204)
async def delete_me(
    payload: DeleteAccountRequest,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    del payload
    counts = await delete_account(
        session,
        user,
        terminator=request.app.state.account_terminator,
    )
    await write_audit(
        session,
        actor_id=user.id,
        action="account.deleted",
        entity="user",
        entity_id=str(user.id),
        diff=counts,
        request=request,
    )
    await session.commit()
    return Response(status_code=204)
