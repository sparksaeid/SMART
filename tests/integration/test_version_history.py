"""Instance pins resolve one published version and history is append-only."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from smart_api.models.instance_version import InstanceVersionHistory
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.services.versioning import PinError, pinned_version, record_pin
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)


def database_url() -> str:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    return url


def config(url: str) -> Config:
    value = Config("alembic.ini")
    value.set_main_option("sqlalchemy.url", url)
    return value


async def seed(url: str) -> tuple[UUID, UUID, UUID, UUID]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = User(
                telegram_id=int(uuid4().int % 1_000_000_000),
                username=f"history_{uuid4().hex[:6]}",
                language="en",
            )
            strategy = Strategy(
                key=f"history_{uuid4().hex[:8]}",
                name="History",
                description="History.",
            )
            session.add_all([user, strategy])
            await session.flush()
            published = StrategyVersion(
                strategy_id=strategy.id,
                version="1.0.0",
                status="published",
                published_at=NOW,
                changelog_en="Initial.",
                changelog_fa="اولیه.",
                params_schema={"type": "object", "properties": {}},
                defaults={},
                min_engine_version="1.0.0",
                content_hash="sha256:" + "a" * 64,
            )
            draft = StrategyVersion(
                strategy_id=strategy.id,
                version="1.1.0",
                status="draft",
                changelog_en="Next.",
                changelog_fa="بعدی.",
                params_schema={"type": "object", "properties": {}},
                defaults={},
                min_engine_version="1.0.0",
                content_hash="sha256:" + "b" * 64,
            )
            session.add_all([published, draft])
            await session.flush()
            instance = StrategyInstance(
                user_id=user.id,
                strategy_version_id=published.id,
                name="History EURUSD",
                params={},
                symbols=["EURUSD"],
                timeframe="M15",
                status="draft",
            )
            session.add(instance)
            await session.flush()
            await record_pin(
                session,
                user_id=user.id,
                instance=instance,
                to_version=published,
                action="created",
            )
            await session.commit()
            return user.id, instance.id, published.id, draft.id
    finally:
        await engine.dispose()


def test_pin_resolution_and_append_only_history() -> None:
    url = database_url()
    command.upgrade(config(url), "head")
    _user_id, instance_id, published_id, draft_id = asyncio.run(seed(url))

    async def scenario() -> None:
        engine = create_async_engine(url, poolclass=NullPool)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with factory() as session:
                instance = await session.get(StrategyInstance, instance_id)
                assert instance is not None
                resolved = await pinned_version(session, instance)
                assert resolved.id == published_id
                rows = (
                    await session.scalars(
                        select(InstanceVersionHistory).where(
                            InstanceVersionHistory.instance_id == instance_id
                        )
                    )
                ).all()
                assert len(rows) == 1
                assert rows[0].action == "created"
                assert rows[0].to_version_id == published_id

                instance.strategy_version_id = draft_id
                await session.commit()
                await session.refresh(instance)
                with pytest.raises(PinError, match="not published"):
                    await pinned_version(session, instance)

            async with factory() as session:
                entry = await session.scalar(
                    select(InstanceVersionHistory).where(
                        InstanceVersionHistory.instance_id == instance_id
                    )
                )
                assert entry is not None
                entry.action = "upgrade"
                with pytest.raises(ValueError, match="append-only"):
                    await session.commit()
                await session.rollback()

            async with factory() as session:
                entry = await session.scalar(
                    select(InstanceVersionHistory).where(
                        InstanceVersionHistory.instance_id == instance_id
                    )
                )
                assert entry is not None
                await session.delete(entry)
                with pytest.raises(ValueError, match="cannot be deleted"):
                    await session.commit()
                await session.rollback()
        finally:
            await engine.dispose()

    asyncio.run(scenario())
