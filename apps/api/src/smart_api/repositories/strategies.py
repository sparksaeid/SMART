"""Admin strategy version publishing with an audit trail."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import cast
from uuid import UUID

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from smart_api.audit import write_audit
from smart_api.models.strategy import StrategyVersion


class StrategyVersionNotFound(LookupError):
    """The requested strategy version does not exist."""


class StrategyVersionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @property
    def session(self) -> AsyncSession:
        return self._session

    async def get(self, version_id: UUID) -> StrategyVersion | None:
        statement = (
            select(StrategyVersion)
            .where(StrategyVersion.id == version_id)
            .options(selectinload(StrategyVersion.strategy))
        )
        return cast(StrategyVersion | None, await self._session.scalar(statement))

    async def publish(
        self,
        version_id: UUID,
        *,
        actor_id: UUID | None = None,
        request: Request | None = None,
    ) -> StrategyVersion:
        version = await self.get(version_id)
        if version is None:
            raise StrategyVersionNotFound(str(version_id))
        if version.status == "published":
            return version

        version.status = "published"
        version.published_at = datetime.now(UTC)
        await write_audit(
            self._session,
            actor_id=actor_id,
            action="strategy.publish",
            entity="strategy_version",
            entity_id=str(version.id),
            diff={"key": version.strategy.key, "version": version.version},
            request=request,
        )
        await self._session.commit()
        await self._session.refresh(version)
        return version
