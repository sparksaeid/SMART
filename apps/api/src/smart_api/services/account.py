"""Tenant-scoped account export and deletion."""

from __future__ import annotations

import csv
import io
import json
import zipfile
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.models.consent import Consent
from smart_api.models.notification import Notification
from smart_api.models.user import User
from smart_api.models.user_settings import UserSettings
from smart_api.notifications.policy import effective_types
from smart_api.notifications.service import preferences_from_settings
from smart_api.repositories.base import TenantContext
from smart_api.repositories.settings import UserSettingsRepository


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


async def export_data(session: AsyncSession, user: User) -> dict[str, Any]:
    tenant = TenantContext(user_id=user.id)
    consents = await session.scalars(
        select(Consent).where(Consent.user_id == user.id).order_by(Consent.accepted_at)
    )
    notifications = await session.scalars(
        select(Notification)
        .where(Notification.user_id == user.id)
        .order_by(Notification.created_at)
    )
    settings = await UserSettingsRepository(session, tenant).get_or_create()

    return {
        "exported_at": datetime.now(UTC).isoformat(),
        "user": {
            "id": str(user.id),
            "telegram_id": user.telegram_id,
            "username": user.username,
            "language": user.language,
            "timezone": user.timezone,
            "theme": user.theme,
            "plan": user.plan,
            "created_at": _iso(user.created_at),
        },
        "consents": [
            {
                "id": str(consent.id),
                "kind": consent.kind,
                "version": consent.version,
                "language": consent.language,
                "text_hash": consent.text_hash,
                "accepted_at": _iso(consent.accepted_at),
            }
            for consent in consents
        ],
        "notifications": [
            {
                "id": str(notification.id),
                "type": notification.type,
                "payload": notification.payload,
                "created_at": _iso(notification.created_at),
                "deliver_after": _iso(notification.deliver_after),
                "read_at": _iso(notification.read_at),
            }
            for notification in notifications
        ],
        "settings": {
            "haptics_enabled": settings.haptics_enabled,
            "number_format": settings.number_format,
            "notification_types": effective_types(preferences_from_settings(settings)),
            "quiet_hours_enabled": settings.quiet_hours_enabled,
            "quiet_hours_start": settings.quiet_hours_start.isoformat()
            if settings.quiet_hours_start
            else None,
            "quiet_hours_end": settings.quiet_hours_end.isoformat()
            if settings.quiet_hours_end
            else None,
        },
    }


def _cell(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _csv_bytes(rows: list[dict[str, Any]], fieldnames: list[str]) -> bytes:
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for row in rows:
        writer.writerow({field: _cell(row.get(field)) for field in fieldnames})
    return output.getvalue().encode("utf-8-sig")


def export_csv(payload: dict[str, Any]) -> bytes:
    buffer = io.BytesIO()
    user = payload["user"]
    settings = payload["settings"]
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("user.csv", _csv_bytes([user], list(user)))
        archive.writestr(
            "consents.csv",
            _csv_bytes(
                payload["consents"],
                ["id", "kind", "version", "language", "text_hash", "accepted_at"],
            ),
        )
        archive.writestr(
            "notifications.csv",
            _csv_bytes(
                payload["notifications"],
                ["id", "type", "payload", "created_at", "deliver_after", "read_at"],
            ),
        )
        archive.writestr("settings.csv", _csv_bytes([settings], list(settings)))
    return buffer.getvalue()


async def delete_account(session: AsyncSession, user: User) -> None:
    # Future account/credential tables must be purged here as well.
    await session.execute(delete(Notification).where(Notification.user_id == user.id))
    await session.execute(delete(Consent).where(Consent.user_id == user.id))
    await session.execute(delete(UserSettings).where(UserSettings.user_id == user.id))
    user.status = "deleted"
    user.deleted_at = datetime.now(UTC)
    user.username = None
    await session.commit()
