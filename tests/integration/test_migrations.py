"""Integration test for the first reversible Alembic migration."""

from __future__ import annotations

import asyncio
import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration


async def _users_table_exists(url: str) -> bool:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            result = await connection.execute(text("SELECT to_regclass('public.users')"))
            return result.scalar_one() is not None
    finally:
        await engine.dispose()


def test_users_migration_upgrade_and_downgrade() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")

    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)

    command.upgrade(config, "head")
    assert asyncio.run(_users_table_exists(url)) is True

    try:
        command.downgrade(config, "base")
        assert asyncio.run(_users_table_exists(url)) is False
    finally:
        command.upgrade(config, "head")
