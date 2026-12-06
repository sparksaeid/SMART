"""Published strategy versions are immutable and publishing is audited."""

from __future__ import annotations

import asyncio
import os
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from smart_api.models.audit import AuditLog
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.repositories.strategies import StrategyVersionRepository
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

CONTENT_HASH = "sha256:" + "a" * 64


def database_url() -> str:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    return url


def upgrade(url: str) -> None:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")


def version_row(strategy_id: UUID, version: str) -> StrategyVersion:
    return StrategyVersion(
        strategy_id=strategy_id,
        version=version,
        changelog_en="Initial release.",
        changelog_fa="انتشار اولیه.",
        params_schema={"type": "object"},
        defaults={"fast_ema": 20},
        min_engine_version="1.0.0",
        content_hash=CONTENT_HASH,
    )


async def create_draft(url: str) -> tuple[UUID, UUID]:
    engine = create_async_engine(url, poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with session_factory() as session:
            strategy = Strategy(key=f"test_{uuid4().hex[:10]}", name="Test Smart")
            session.add(strategy)
            await session.flush()
            version = version_row(strategy.id, "1.0.0")
            session.add(version)
            await session.commit()
            await session.refresh(version)
            return strategy.id, version.id
    finally:
        await engine.dispose()


async def publish(url: str, version_id: UUID) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with session_factory() as session:
            published = await StrategyVersionRepository(session).publish(version_id)
            assert published.status == "published"
            assert published.published_at is not None
            audit = await session.scalar(
                select(AuditLog).where(
                    AuditLog.action == "strategy.publish",
                    AuditLog.entity_id == str(version_id),
                )
            )
            assert audit is not None
            assert audit.diff["version"] == "1.0.0"
    finally:
        await engine.dispose()


async def tamper(url: str, version_id: UUID) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            with pytest.raises(DBAPIError):
                await connection.execute(
                    text("UPDATE strategy_versions SET version = '9.9.9' WHERE id = :id"),
                    {"id": version_id},
                )
            await connection.rollback()
        async with engine.connect() as connection:
            with pytest.raises(DBAPIError):
                await connection.execute(
                    text("DELETE FROM strategy_versions WHERE id = :id"),
                    {"id": version_id},
                )
            await connection.rollback()
    finally:
        await engine.dispose()


async def edit_draft(url: str, strategy_id: UUID) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with session_factory() as session:
            draft = version_row(strategy_id, "1.0.1")
            session.add(draft)
            await session.commit()
            await session.refresh(draft)
            draft.changelog_en = "Updated draft."
            await session.commit()
            await session.refresh(draft)
            assert draft.changelog_en == "Updated draft."
    finally:
        await engine.dispose()


def test_draft_to_published_is_audited() -> None:
    url = database_url()
    upgrade(url)
    _, version_id = asyncio.run(create_draft(url))

    asyncio.run(publish(url, version_id))


def test_published_version_rejects_update_and_delete() -> None:
    url = database_url()
    upgrade(url)
    _, version_id = asyncio.run(create_draft(url))
    asyncio.run(publish(url, version_id))

    asyncio.run(tamper(url, version_id))


def test_draft_version_remains_editable() -> None:
    url = database_url()
    upgrade(url)
    strategy_id, _ = asyncio.run(create_draft(url))

    asyncio.run(edit_draft(url, strategy_id))
