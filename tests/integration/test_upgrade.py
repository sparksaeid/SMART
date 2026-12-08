"""Atomic upgrade migrates params, records history and leaves old pin on failure."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from smart_api.models.audit import AuditLog
from smart_api.models.instance_version import InstanceVersionHistory
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.services.upgrade import UpgradeError, upgrade_instance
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


SCHEMA_ONE = {
    "type": "object",
    "required": ["lookback"],
    "properties": {"lookback": {"type": "integer"}, "old_fast": {"type": "integer"}},
}


def schema_two(required: list[str] | None = None) -> dict[str, Any]:
    return {
        "type": "object",
        "required": required or ["lookback"],
        "properties": {
            "lookback": {"type": "integer"},
            "threshold": {"type": "number", "default": 0.5},
            "fast": {"type": "integer", "x-renamed-from": "old_fast"},
        },
    }


async def seed(url: str, *, broken: bool = False) -> tuple[UUID, UUID, UUID, UUID]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = User(
                telegram_id=int(uuid4().int % 1_000_000_000),
                username=f"upgrade_{uuid4().hex[:6]}",
                language="en",
            )
            strategy = Strategy(
                key=f"upgrade_{uuid4().hex[:8]}", name="Upgrade", description="Upgrade."
            )
            session.add_all([user, strategy])
            await session.flush()
            current = StrategyVersion(
                strategy_id=strategy.id,
                version="1.0.0",
                status="published",
                published_at=NOW,
                changelog_en="Initial.",
                changelog_fa="اولیه.",
                params_schema=SCHEMA_ONE,
                defaults={"lookback": 20, "old_fast": 10},
                min_engine_version="1.0.0",
                content_hash="sha256:" + "a" * 64,
            )
            candidate = StrategyVersion(
                strategy_id=strategy.id,
                version="1.1.0",
                status="published",
                published_at=NOW,
                changelog_en="Next.",
                changelog_fa="بعدی.",
                params_schema=schema_two(["lookback", "missing"] if broken else ["lookback"]),
                defaults={"lookback": 30, "threshold": 0.5, "fast": 12},
                min_engine_version="1.0.0",
                content_hash="sha256:" + "b" * 64,
            )
            session.add_all([current, candidate])
            await session.flush()
            instance = StrategyInstance(
                user_id=user.id,
                strategy_version_id=current.id,
                name="Upgrade EURUSD",
                params={"lookback": 20, "old_fast": 10},
                symbols=["EURUSD"],
                timeframe="M15",
                status="active",
                paper_status="paused",
            )
            session.add(instance)
            await session.commit()
            return user.id, instance.id, current.id, candidate.id
    finally:
        await engine.dispose()


def test_upgrade_migrates_params_and_writes_history() -> None:
    url = database_url()
    command.upgrade(config(url), "head")
    user_id, instance_id, _current_id, candidate_id = asyncio.run(seed(url))

    async def scenario() -> None:
        engine = create_async_engine(url, poolclass=NullPool)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with factory() as session:
                user = await session.get(User, user_id)
                assert user is not None
                upgraded = await upgrade_instance(
                    session,
                    user,
                    instance_id,
                    candidate_id,
                    resume_paper=True,
                    now=NOW,
                )
                assert upgraded.params == {
                    "lookback": 20,
                    "threshold": 0.5,
                    "fast": 10,
                }
                assert upgraded.paper_status == "running"
                history = (
                    await session.scalars(
                        select(InstanceVersionHistory).where(
                            InstanceVersionHistory.instance_id == instance_id
                        )
                    )
                ).all()
                assert len(history) == 1
                assert history[0].action == "upgrade"
                assert history[0].from_version_id != history[0].to_version_id
                assert history[0].from_params["lookback"] == 20
                assert history[0].to_params["fast"] == 10
                audit = await session.scalar(
                    select(AuditLog).where(
                        AuditLog.actor_id == user_id,
                        AuditLog.action == "instance.upgrade",
                    )
                )
                assert audit is not None

                with pytest.raises(UpgradeError, match="not newer"):
                    await upgrade_instance(session, user, instance_id, candidate_id)
        finally:
            await engine.dispose()

    asyncio.run(scenario())


def test_failed_parameter_migration_keeps_old_pin() -> None:
    url = database_url()
    command.upgrade(config(url), "head")
    user_id, instance_id, current_id, candidate_id = asyncio.run(seed(url, broken=True))

    async def scenario() -> None:
        engine = create_async_engine(url, poolclass=NullPool)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with factory() as session:
                user = await session.get(User, user_id)
                assert user is not None
                with pytest.raises(UpgradeError, match="parameter migration failed"):
                    await upgrade_instance(session, user, instance_id, candidate_id)
                await session.rollback()
            async with factory() as session:
                instance = await session.get(StrategyInstance, instance_id)
                assert instance is not None
                assert instance.strategy_version_id == current_id
        finally:
            await engine.dispose()

    asyncio.run(scenario())
