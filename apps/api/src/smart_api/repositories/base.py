"""Tenant-scoped repository base: no query is allowed to span users."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import Select
from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True, slots=True)
class TenantContext:
    user_id: UUID


class TenantRepository:
    model: type[Any]

    def __init__(self, session: AsyncSession, tenant: TenantContext) -> None:
        self._session = session
        self._tenant = tenant

    @property
    def session(self) -> AsyncSession:
        return self._session

    @property
    def tenant(self) -> TenantContext:
        return self._tenant

    def scoped(self, statement: Select[Any]) -> Select[Any]:
        user_id_column = self.model.user_id
        return statement.where(user_id_column == self._tenant.user_id)
