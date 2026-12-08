"""Platform maintenance flag stored in Redis with audit."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from uuid import UUID

from fastapi import Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.audit import write_audit
from smart_api.schemas.admin_instances import MaintenanceResponse, MaintenanceUpdate

KEY = "smart:maintenance"
DEFAULT_MESSAGE_EN = "Smart is under maintenance. Please try again shortly."
DEFAULT_MESSAGE_FA = "اسمارت در حال نگهداری است. لطفاً کمی بعد دوباره تلاش کنید."


class MaintenanceError(RuntimeError):
    """The maintenance update is incomplete."""


async def read_maintenance(redis: Redis) -> MaintenanceResponse:
    try:
        raw = await redis.get(KEY)
    except Exception:
        raw = None
    if raw is None:
        return MaintenanceResponse(
            enabled=False,
            message_en=DEFAULT_MESSAGE_EN,
            message_fa=DEFAULT_MESSAGE_FA,
            updated_at=None,
        )
    try:
        payload = json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw)
        updated = payload.get("updated_at")
        return MaintenanceResponse(
            enabled=bool(payload.get("enabled", False)),
            message_en=str(payload.get("message_en") or DEFAULT_MESSAGE_EN),
            message_fa=str(payload.get("message_fa") or DEFAULT_MESSAGE_FA),
            updated_at=datetime.fromisoformat(updated) if updated else None,
        )
    except (TypeError, ValueError, json.JSONDecodeError):
        return MaintenanceResponse(
            enabled=False,
            message_en=DEFAULT_MESSAGE_EN,
            message_fa=DEFAULT_MESSAGE_FA,
            updated_at=None,
        )


async def set_maintenance(
    session: AsyncSession,
    redis: Redis,
    *,
    admin_id: UUID,
    payload: MaintenanceUpdate,
    request: Request | None = None,
) -> MaintenanceResponse:
    previous = await read_maintenance(redis)
    message_en = (payload.message_en or previous.message_en).strip()
    message_fa = (payload.message_fa or previous.message_fa).strip()
    if payload.enabled and (not message_en or not message_fa):
        raise MaintenanceError("both maintenance messages are required")
    moment = datetime.now(UTC)
    state = {
        "enabled": payload.enabled,
        "message_en": message_en,
        "message_fa": message_fa,
        "updated_at": moment.isoformat(),
    }
    await redis.set(KEY, json.dumps(state))
    await write_audit(
        session,
        actor_id=admin_id,
        action=("admin.maintenance_enabled" if payload.enabled else "admin.maintenance_disabled"),
        entity="platform",
        entity_id="maintenance",
        diff={
            "from": {"enabled": previous.enabled},
            "to": {"enabled": payload.enabled},
            "message_en": message_en,
            "message_fa": message_fa,
        },
        request=request,
    )
    await session.commit()
    return MaintenanceResponse(
        enabled=payload.enabled,
        message_en=message_en,
        message_fa=message_fa,
        updated_at=moment,
    )
