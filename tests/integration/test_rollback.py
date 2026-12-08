"""Rollback restores the exact previous pin/params and is audited."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from smart_api.models.audit import AuditLog
from smart_api.models.instance_version import InstanceVersionHistory
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.services.upgrade import RollbackError, rollback_instance, upgrade_instance
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
SCHEMA_ONE = {
    "type": "object",
    "required": ["lookback"],
    "properties": {"lookback": {"type": "integer"}, "old_fast": {"type": "integer"}},
}
SCHEMA_TWO = {
    "type": "object",
    "required": ["lookback"],
    "properties": {
        "lookback": {"type": "integer"},
        "threshold": {"type": "number", "default": 0.5},
        "fast": {"type": "integer", "x-renamed-from": "old_fast"},
    },
}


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
                username=f"rollback_{uuid4().hex[:6]}",
                language="en",
            )
            strategy = Strategy(
                key=f"rollback_{uuid4().hex[:8]}", name="Rollback", description="Rollback."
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
                params_schema=SCHEMA_TWO,
                defaults={"lookback": 30, "threshold": 0.5, "fast": 12},
                min_engine_version="1.0.0",
                content_hash="sha256:" + "b" * 64,
            )
            session.add_all([current, candidate])
            await session.flush()
            instance = StrategyInstance(
                user_id=user.id,
                strategy_version_id=current.id,
                name="Rollback EURUSD",
                params={"lookback": 20, "old_fast": 10},
                symbols=["EURUSD"],
                timeframe="M15",
                status="active",
                paper_status="running",
            )
            session.add(instance)
            await session.commit()
            return user.id, instance.id, current.id, candidate.id
    finally:
        await engine.dispose()


def test_rollback_restores_previous_pin_and_params() -> None:
    url = database_url()
    command.upgrade(config(url), "head")
    user_id, instance_id, current_id, candidate_id = asyncio.run(seed(url))

    async def scenario() -> None:
        engine = create_async_engine(url, poolclass=NullPool)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with factory() as session:
                user = await session.get(User, user_id)
                assert user is not None
                await upgrade_instance(session, user, instance_id, candidate_id, now=NOW)
                restored = await rollback_instance(session, user, instance_id)

                assert restored.strategy_version_id == current_id
                assert restored.params == {"lookback": 20, "old_fast": 10}
                history = (
                    await session.scalars(
                        select(InstanceVersionHistory)
                        .where(InstanceVersionHistory.instance_id == instance_id)
                        .order_by(InstanceVersionHistory.created_at)
                    )
                ).all()
                assert [entry.action for entry in history] == ["upgrade", "rollback"]
                assert history[1].to_params == {"lookback": 20, "old_fast": 10}
                audit = await session.scalar(
                    select(AuditLog).where(
                        AuditLog.actor_id == user_id,
                        AuditLog.action == "instance.rollback",
                    )
                )
                assert audit is not None

                with pytest.raises(RollbackError, match="already on the previous"):
                    await rollback_instance(session, user, instance_id)
        finally:
            await engine.dispose()

    asyncio.run(scenario())
