"""Per-instance risk, session and news configuration payloads."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class InstanceConfigResponse(BaseModel):
    risk_profile: dict[str, Any]
    session_config: dict[str, Any]
    news_config: dict[str, Any]
    caps: dict[str, Any]
    clamped: list[dict[str, Any]] = Field(default_factory=list)


class InstanceConfigUpdate(BaseModel):
    risk_profile: dict[str, Any] | None = None
    session_config: dict[str, Any] | None = None
    news_config: dict[str, Any] | None = None
