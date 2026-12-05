"""Write redacted audit entries for security-relevant actions."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import Request
from smart_core.scrub import redact_value
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.models.audit import AuditLog


def request_metadata(request: Request | None) -> dict[str, str | None]:
    if request is None:
        return {"request_id": None, "ip": None, "user_agent": None}
    return {
        "request_id": (str(getattr(request.state, "request_id", "")) or None),
        "ip": request.client.host[:64] if request.client else None,
        "user_agent": (request.headers.get("user-agent") or "")[:256] or None,
    }


async def write_audit(
    session: AsyncSession,
    *,
    actor_id: UUID | None,
    action: str,
    entity: str,
    entity_id: str | None = None,
    diff: dict[str, Any] | None = None,
    request: Request | None = None,
) -> AuditLog:
    metadata = request_metadata(request)
    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        entity=entity,
        entity_id=entity_id[:64] if entity_id else None,
        diff=redact_value(diff or {}),
        request_id=metadata["request_id"],
        ip=metadata["ip"],
        user_agent=metadata["user_agent"],
    )
    session.add(entry)
    await session.flush()
    return entry
