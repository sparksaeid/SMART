"""User persistence for verified Telegram identities."""

from __future__ import annotations

from collections.abc import Collection

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.auth.telegram import TelegramUser
from smart_api.models.user import User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert_telegram_user(
        self,
        identity: TelegramUser,
        admin_ids: Collection[int],
    ) -> User:
        user = await self._session.scalar(select(User).where(User.telegram_id == identity.id))
        if user is None:
            user = User(
                telegram_id=identity.id,
                username=identity.username,
                language=identity.language,
                role="admin" if identity.id in admin_ids else "user",
            )
            self._session.add(user)
            try:
                await self._session.commit()
            except IntegrityError:
                await self._session.rollback()
                user = await self._session.scalar(
                    select(User).where(User.telegram_id == identity.id)
                )
                if user is None:
                    raise
        elif identity.username and identity.username != user.username:
            user.username = identity.username
            await self._session.commit()

        await self._session.refresh(user)
        return user
