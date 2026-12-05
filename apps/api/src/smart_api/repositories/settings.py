"""Tenant-scoped user settings; currently notification preferences only."""

from __future__ import annotations

from typing import cast

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from smart_api.models.user_settings import UserSettings
from smart_api.repositories.base import TenantRepository


class UserSettingsRepository(TenantRepository):
    model = UserSettings

    async def get(self) -> UserSettings | None:
        statement = select(UserSettings)
        return cast(UserSettings | None, await self.session.scalar(self.scoped(statement)))

    async def get_or_create(self) -> UserSettings:
        existing = await self.get()
        if existing is not None:
            return existing

        settings = UserSettings(user_id=self.tenant.user_id)
        self.session.add(settings)
        try:
            await self.session.commit()
        except IntegrityError:
            await self.session.rollback()
            existing = await self.get()
            if existing is None:
                raise
            return existing

        await self.session.refresh(settings)
        return settings
