"""Per-instance risk, session and news config persistence and clamping."""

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
USER_A = 7411
USER_B = 7412
NOW = datetime(2026, 12, 9, 10, 0, tzinfo=UTC)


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
            user = User(telegram_id=USER_A, username="config", language="en")
            other = User(telegram_id=USER_B, username="other", language="en")
            strategy = Strategy(
                key=f"config_{uuid4().hex[:8]}", name="Config", description="Config."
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
                name="Config EURUSD",
                params={},
                symbols=["EURUSD"],
                timeframe="M15",
                status="active",
                paper_status="stopped",
            )
            session.add(instance)
            await session.commit()
            return str(user.id), str(other.id), instance.id
    finally:
        await engine.dispose()


def test_instance_config_defaults_clamps_and_persists() -> None:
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

    app = create_app(settings(url))
    with TestClient(app) as client:
        current = client.get(f"/api/v1/instances/{instance_id}/config", headers=auth(token))
        assert current.status_code == 200
        body = current.json()
        assert body["risk_profile"]["max_risk_per_trade_pct"] == "1"
        assert body["session_config"]["timezone"] == "Europe/London"
        assert body["news_config"]["minutes_before"] == 30
        assert body["caps"]["max_risk_per_trade_pct"] == "2"

        updated = client.put(
            f"/api/v1/instances/{instance_id}/config",
            headers=auth(token),
            json={
                "risk_profile": {
                    **body["risk_profile"],
                    "max_risk_per_trade_pct": "9",
                    "daily_loss_limit_pct": "25",
                },
                "session_config": {
                    **body["session_config"],
                    "timezone": "Asia/Tokyo",
                },
                "news_config": {
                    **body["news_config"],
                    "minutes_before": 45,
                    "protect_open_positions": True,
                },
            },
        )
        assert updated.status_code == 200, updated.json()
        saved = updated.json()
        assert saved["risk_profile"]["max_risk_per_trade_pct"] == "2"
        assert saved["risk_profile"]["daily_loss_limit_pct"] == "10"
        assert saved["session_config"]["timezone"] == "Asia/Tokyo"
        assert saved["news_config"]["minutes_before"] == 45
        assert saved["news_config"]["protect_open_positions"] is True
        assert {item["field"] for item in saved["clamped"]} == {
            "max_risk_per_trade_pct",
            "daily_loss_limit_pct",
        }

        persisted = client.get(f"/api/v1/instances/{instance_id}/config", headers=auth(token))
        assert persisted.json()["session_config"]["timezone"] == "Asia/Tokyo"

        invalid = client.put(
            f"/api/v1/instances/{instance_id}/config",
            headers=auth(token),
            json={"session_config": {"timezone": "Not/AZone", "windows": {}}},
        )
        assert invalid.status_code == 422

        forbidden = client.get(f"/api/v1/instances/{instance_id}/config", headers=auth(other_token))
        assert forbidden.status_code == 404

    async def audits() -> int:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with async_sessionmaker(engine)() as session:
                rows = (
                    await session.scalars(
                        select(AuditLog).where(
                            AuditLog.action == "instance.config_updated",
                            AuditLog.entity_id == str(instance_id),
                        )
                    )
                ).all()
                return len(rows)
        finally:
            await engine.dispose()

    assert asyncio.run(audits()) == 1
