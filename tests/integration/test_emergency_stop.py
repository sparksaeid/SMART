"""Emergency stop: deliberate hold, flatten request, audit and notification."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.audit import AuditLog
from smart_api.models.notification import Notification
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_core.config import Settings
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
USER_A = 7311
USER_B = 7312
NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)


class IntegrationSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def settings(url: str) -> IntegrationSettings:
    return IntegrationSettings.model_validate(
        {
            "app_env": "dev",
            "database_url": url,
            "jwt_secret": JWT_SECRET,
            "telegram_bot_token": BOT_TOKEN,
        }
    )


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def clear(url: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM users WHERE telegram_id IN (:a, :b)"),
                {"a": USER_A, "b": USER_B},
            )
    finally:
        await engine.dispose()


async def seed(url: str) -> tuple[str, str, UUID]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = User(telegram_id=USER_A, username="emergency", language="en")
            other = User(telegram_id=USER_B, username="other", language="en")
            strategy = Strategy(
                key=f"emergency_{uuid4().hex[:8]}", name="Emergency", description="Stop."
            )
            session.add_all([user, other, strategy])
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
                content_hash="sha256:" + "a" * 64,
            )
            session.add(version)
            await session.flush()
            instance = StrategyInstance(
                user_id=user.id,
                strategy_version_id=version.id,
                name="Emergency EURUSD",
                params={},
                symbols=["EURUSD"],
                timeframe="M15",
                status="active",
                paper_status="running",
                paper_run_since=NOW,
            )
            session.add(instance)
            await session.commit()
            return str(user.id), str(other.id), instance.id
    finally:
        await engine.dispose()


def test_emergency_stop_requires_hold_and_requests_flatten() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    asyncio.run(clear(url))
    user_id, other_id, instance_id = asyncio.run(seed(url))
    token = create_access_token(user_id, JWT_SECRET)
    other_token = create_access_token(other_id, JWT_SECRET)

    async def inspect() -> None:
        engine = create_async_engine(url, poolclass=NullPool)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with factory() as session:
                instance = await session.get(StrategyInstance, instance_id)
                assert instance is not None
                assert instance.risk_pause_reason == "emergency_stop"
                assert instance.paper_state["emergency_stop"]["flatten_requested"] is True
                notification = await session.scalar(
                    select(Notification).where(
                        Notification.user_id == UUID(user_id),
                        Notification.type == "instance_stopped",
                    )
                )
                assert notification is not None
                audit = await session.scalar(
                    select(AuditLog).where(
                        AuditLog.actor_id == UUID(user_id),
                        AuditLog.action == "instance.emergency_stop",
                    )
                )
                assert audit is not None
        finally:
            await engine.dispose()

    try:
        with TestClient(create_app(settings(url))) as client:
            short = client.post(
                f"/api/v1/instances/{instance_id}/emergency-stop",
                json={"mode": "flatten", "hold_ms": 300, "confirmed": True},
                headers=auth(token),
            )
            assert short.status_code == 422

            stopped = client.post(
                f"/api/v1/instances/{instance_id}/emergency-stop",
                json={"mode": "flatten", "hold_ms": 1500, "confirmed": True},
                headers=auth(token),
            )
            assert stopped.status_code == 200
            body = stopped.json()
            assert body["paper_status"] == "paused"
            assert body["flatten_requested"] is True

            detail = client.get(f"/api/v1/instances/{instance_id}", headers=auth(token))
            assert detail.status_code == 200
            assert detail.json()["paper_status"] == "paused"

            unconfirmed = client.post(
                f"/api/v1/instances/{instance_id}/emergency-stop",
                json={"mode": "pause", "hold_ms": 1500, "confirmed": False},
                headers=auth(token),
            )
            assert unconfirmed.status_code == 422

            foreign = client.post(
                f"/api/v1/instances/{instance_id}/emergency-stop",
                json={"mode": "pause", "hold_ms": 1500, "confirmed": True},
                headers=auth(other_token),
            )
            assert foreign.status_code == 404

        asyncio.run(inspect())
    finally:
        asyncio.run(clear(url))
