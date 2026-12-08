"""Admin role enforcement dependency."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from smart_core.errors import AppError, ErrorCode

from smart_api.auth.dependencies import get_current_user
from smart_api.models.user import User


async def get_admin_user(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    if user.role != "admin":
        raise AppError(ErrorCode.FORBIDDEN, "Admin access required", status_code=403)
    return user
