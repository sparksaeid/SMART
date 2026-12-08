"""Published strategy versions reject ORM updates and deletes."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from smart_api.models.strategy import Strategy, StrategyVersion
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration


def database_url() -> str:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    return url


def config(url: str) -> Config:
    value = Config("alembic.ini")
    value.set_main_option("sqlalchemy.url", url)
    return value


async def seed(url: str, key: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            strategy = Strategy(key=key, name="Immutable", description="Immutable.")
            session.add(strategy)
            await session.flush()
            session.add(
                StrategyVersion(
                    strategy_id=strategy.id,
                    version="1.0.0",
                    status="published",
                    published_at=datetime(2026, 12, 8, 12, 0, tzinfo=UTC),
                    changelog_en="Initial.",
                    changelog_fa="اولیه.",
                    params_schema={"type": "object", "properties": {}},
                    defaults={},
                    min_engine_version="1.0.0",
                    content_hash="sha256:" + "a" * 64,
                )
            )
            await session.commit()
    finally:
        await engine.dispose()


def test_published_version_rejects_update_and_delete() -> None:
    url = database_url()
    command.upgrade(config(url), "head")
    key = f"immutable_{uuid4().hex[:8]}"
    asyncio.run(seed(url, key))

    async def violates() -> None:
        engine = create_async_engine(url, poolclass=NullPool)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with factory() as session:
                version = await session.scalar(
                    select(StrategyVersion).join(Strategy).where(Strategy.key == key)
                )
                assert version is not None
                version.changelog_en = "Changed."
                with pytest.raises(ValueError, match="immutable"):
                    await session.commit()
                await session.rollback()

            async with factory() as session:
                version = await session.scalar(
                    select(StrategyVersion).join(Strategy).where(Strategy.key == key)
                )
                assert version is not None
                await session.delete(version)
                with pytest.raises(ValueError, match="cannot be deleted"):
                    await session.commit()
                await session.rollback()
        finally:
            await engine.dispose()

    asyncio.run(violates())
