"""Tenant-scoped notification persistence."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID

from sqlalchemy import func, select, update

from smart_api.models.notification import Notification
from smart_api.repositories.base import TenantRepository


class NotificationRepository(TenantRepository):
    model = Notification

    async def list_recent(self, limit: int) -> list[Notification]:
        statement = select(Notification).order_by(Notification.created_at.desc()).limit(limit)
        rows = await self.session.scalars(self.scoped(statement))
        return list(rows)

    async def unread_count(self) -> int:
        statement = select(func.count(Notification.id)).where(
            Notification.user_id == self.tenant.user_id,
            Notification.read_at.is_(None),
        )
        return int(await self.session.scalar(statement) or 0)

    async def mark_read(self, notification_id: UUID) -> Notification | None:
        statement = select(Notification).where(Notification.id == notification_id)
        notification = cast(Notification | None, await self.session.scalar(self.scoped(statement)))
        if notification is None:
            return None
        if notification.read_at is None:
            notification.read_at = datetime.now(UTC)
            await self.session.commit()
            await self.session.refresh(notification)
        return notification

    async def mark_all_read(self) -> int:
        statement = (
            update(Notification)
            .where(
                Notification.user_id == self.tenant.user_id,
                Notification.read_at.is_(None),
            )
            .values(read_at=datetime.now(UTC))
            .returning(Notification.id)
        )
        result = await self.session.execute(statement)
        updated = len(result.scalars().all())
        await self.session.commit()
        return updated

    async def create(
        self,
        *,
        notification_type: str,
        payload: dict[str, Any],
        deliver_after: datetime | None,
    ) -> Notification:
        notification = Notification(
            user_id=self.tenant.user_id,
            type=notification_type,
            payload=payload,
            deliver_after=deliver_after,
        )
        self.session.add(notification)
        await self.session.commit()
        await self.session.refresh(notification)
        return notification
