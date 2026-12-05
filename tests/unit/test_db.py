"""Unit tests for the SQLAlchemy base conventions and user table contract."""

from __future__ import annotations

from typing import cast

from smart_api.models import Base, User
from sqlalchemy import Table


def test_base_uses_named_constraints() -> None:
    convention = Base.metadata.naming_convention
    assert convention["pk"] == "pk_%(table_name)s"
    assert convention["ck"] == "ck_%(table_name)s_%(constraint_name)s"


def test_users_table_contract() -> None:
    table = cast(Table, User.__table__)
    assert table.name == "users"
    assert table.c.id.primary_key
    assert table.c.telegram_id.unique
    assert table.c.telegram_id.index is not False
    assert "ck_users_language" in {constraint.name for constraint in table.constraints}
    assert "created_at" in table.c
    assert "deleted_at" in table.c
