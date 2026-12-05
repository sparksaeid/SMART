"""Unit tests for the tenant-scoped repository base."""

from __future__ import annotations

import uuid
from typing import cast

from smart_api.repositories.base import TenantContext, TenantRepository
from smart_core.db import Base, TenantScopedMixin, UUIDPrimaryKeyMixin
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


class Widget(UUIDPrimaryKeyMixin, TenantScopedMixin, Base):
    __tablename__ = "test_widgets"


class WidgetRepository(TenantRepository):
    model = Widget


def test_scoped_select_filters_by_tenant() -> None:
    tenant = TenantContext(user_id=uuid.uuid4())
    repository = WidgetRepository(cast(AsyncSession, object()), tenant)

    statement = repository.scoped(select(Widget))

    assert "test_widgets.user_id" in str(statement)
    assert repository.tenant == tenant


def test_tenant_mixin_indexes_user_id() -> None:
    assert Widget.__table__.c.user_id.index is True
    assert Widget.__table__.c.user_id.nullable is False
