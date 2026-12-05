"""Current-user profile endpoint."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from smart_api.auth.dependencies import get_current_user
from smart_api.models.user import User
from smart_api.schemas.user import AuthUser

router = APIRouter(prefix="/me", tags=["me"])


@router.get("", response_model=AuthUser)
async def get_me(
    user: Annotated[User, Depends(get_current_user)],
) -> AuthUser:
    return AuthUser.model_validate(user)
