"""Risk decisions persist, pause the instance, notify and resume explicitly."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from smart_api.models.audit import AuditLog
from smart_api.models.notification import Notification
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.services.risk import RiskResumeError, record_decision, resume
from smart_risk import RiskAction, RiskDecision, RiskReason
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

TELEGRAM_ID = 8910
NOW = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)


async def delete_user(url: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM users WHERE telegram_id = :telegram_id"),
                {"telegram_id": TELEGRAM_ID},
            )
    finally:
        await engine.dispose()


async def seed(url: str) -> tuple[UUID, UUID]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = User(telegram_id=TELEGRAM_ID, username="risk", language="en")
            strategy = Strategy(
                key=f"risk_{uuid4().hex[:8]}", name="Risk", description="Risk pause."
            )
            session.add_all([user, strategy])
            await session.flush()
            version = StrategyVersion(
                strategy_id=strategy.id,
                version="1.0.0",
                status="published",
                published_at=NOW,
                changelog_en="Initial.",
                changelog_fa="اولیه.",
                params_schema={"type": "object", "properties": {}},
                defaults={},
                min_engine_version="1.0.0",
                content_hash="sha256:" + "e" * 64,
            )
            session.add(version)
            await session.flush()
            instance = StrategyInstance(
                user_id=user.id,
                strategy_version_id=version.id,
                name="Risk EURUSD",
                params={},
                symbols=["EURUSD"],
                timeframe="M15",
                status="active",
                paper_status="running",
                paper_run_since=NOW,
            )
            session.add(instance)
            await session.commit()
            return user.id, instance.id
    finally:
        await engine.dispose()


def database_url() -> str:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    return url


def config(url: str) -> Config:
    value = Config("alembic.ini")
    value.set_main_option("sqlalchemy.url", url)
    return value


def test_daily_loss_pauses_notifies_and_resume_is_explicit() -> None:
    url = database_url()
    command.upgrade(config(url), "head")
    asyncio.run(delete_user(url))
    user_id, instance_id = asyncio.run(seed(url))

    async def scenario() -> None:
        engine = create_async_engine(url, poolclass=NullPool)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with factory() as session:
                user = await session.get(User, user_id)
                instance = await session.get(StrategyInstance, instance_id)
                assert user is not None and instance is not None
                record = await record_decision(
                    session,
                    user,
                    instance,
                    RiskDecision(RiskAction.REJECT, RiskReason.DAILY_LOSS, risk_pct=Decimal("5")),
                    context={"limit": "5"},
                    now=NOW,
                )
                assert record.reason == "daily_loss"
                await session.refresh(instance)
                assert instance.paper_status == "paused"
                assert instance.risk_paused_at == NOW
                assert instance.risk_pause_reason == "daily_loss"

                notification = await session.scalar(
                    select(Notification).where(
                        Notification.user_id == user_id,
                        Notification.type == "risk_guard_triggered",
                    )
                )
                assert notification is not None
                assert notification.payload["reason"] == "daily_loss"
                audit = await session.scalar(
                    select(AuditLog).where(
                        AuditLog.actor_id == user_id,
                        AuditLog.action == "risk.pause",
                    )
                )
                assert audit is not None

                resumed = await resume(session, user, instance_id)
                assert resumed.paper_status == "running"
                assert resumed.risk_paused_at is None
                assert resumed.risk_pause_reason is None
                with pytest.raises(RiskResumeError):
                    await resume(session, user, instance_id)
        finally:
            await engine.dispose()

    try:
        asyncio.run(scenario())
    finally:
        asyncio.run(delete_user(url))
