"""Public user representation (never includes credentials)."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, ConfigDict


class AuthUser(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    telegram_id: int
    username: str | None
    language: str
    timezone: str
    theme: str
    role: str
    plan: str
