"""Read scrubbed structured logs and append-only audit rows."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.models.audit import AuditLog
from smart_api.schemas.admin_logs import AuditEntryItem, LogEntryItem

MAX_BYTES = 5 * 1024 * 1024
MAX_LINES = 5000
RESERVED = {"timestamp", "level", "event", "request_id", "user_id"}


def read_logs(
    log_dir: Path | None,
    *,
    request_id: str | None,
    user_id: str | None,
    level: str | None,
    query: str | None,
    limit: int,
    offset: int,
) -> tuple[list[LogEntryItem], int]:
    if log_dir is None or not log_dir.exists():
        return [], 0
    matches: list[tuple[str, dict[str, Any]]] = []
    for path in sorted(log_dir.glob("*.jsonl")):
        for raw in _tail(path):
            try:
                entry = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if not isinstance(entry, dict):
                continue
            if request_id and str(entry.get("request_id")) != request_id:
                continue
            if user_id and str(entry.get("user_id")) != user_id:
                continue
            if level and str(entry.get("level", "")).upper() != level.upper():
                continue
            if query and query.lower() not in raw.lower():
                continue
            timestamp = str(entry.get("timestamp", ""))
            matches.append((timestamp, entry))
    matches.sort(key=lambda item: item[0], reverse=True)
    items = [_log_item(entry) for _timestamp, entry in matches[offset : offset + limit]]
    return items, len(matches)


async def read_audit(
    session: AsyncSession,
    *,
    actor_id: UUID | None,
    action: str | None,
    entity: str | None,
    request_id: str | None,
    limit: int,
    offset: int,
) -> tuple[list[AuditEntryItem], int]:
    filters = []
    if actor_id is not None:
        filters.append(AuditLog.actor_id == actor_id)
    if action:
        filters.append(AuditLog.action == action)
    if entity:
        filters.append(AuditLog.entity == entity)
    if request_id:
        filters.append(AuditLog.request_id == request_id)
    total = int(
        await session.scalar(select(func.count()).select_from(AuditLog).where(*filters)) or 0
    )
    rows = (
        await session.scalars(
            select(AuditLog)
            .where(*filters)
            .order_by(AuditLog.created_at.desc(), AuditLog.id)
            .offset(offset)
            .limit(limit)
        )
    ).all()
    return [
        AuditEntryItem(
            id=row.id,
            actor_id=row.actor_id,
            action=row.action,
            entity=row.entity,
            entity_id=row.entity_id,
            diff=row.diff,
            request_id=row.request_id,
            ip=row.ip,
            created_at=row.created_at,
        )
        for row in rows
    ], total


def _tail(path: Path) -> list[str]:
    size = path.stat().st_size
    with path.open("rb") as handle:
        if size > MAX_BYTES:
            handle.seek(-MAX_BYTES, 2)
        data = handle.read().decode("utf-8", "ignore")
    return data.splitlines()[-MAX_LINES:]


def _log_item(entry: dict[str, Any]) -> LogEntryItem:
    data = {key: value for key, value in entry.items() if key not in RESERVED}
    return LogEntryItem(
        timestamp=_optional(entry.get("timestamp")),
        level=_optional(entry.get("level")),
        event=_optional(entry.get("event")),
        request_id=_optional(entry.get("request_id")),
        user_id=_optional(entry.get("user_id")),
        data=data,
    )


def _optional(value: object) -> str | None:
    return None if value is None else str(value)
