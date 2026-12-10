"""News API: tenant affects badge, filters and health."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.news import NewsEventRecord, NewsSyncState
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_core.config import Settings
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
TELEGRAM_ID = 7301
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
                text("DELETE FROM users WHERE telegram_id = :id"), {"id": TELEGRAM_ID}
            )
            await connection.execute(text("DELETE FROM news_events"))
            await connection.execute(text("DELETE FROM news_sync_state"))
    finally:
        await engine.dispose()


async def seed(url: str) -> str:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = User(telegram_id=TELEGRAM_ID, username="news_api", language="en")
            strategy = Strategy(key=f"news_{uuid4().hex[:8]}", name="News", description="News API.")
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
                content_hash="sha256:" + "f" * 64,
            )
            session.add(version)
            await session.flush()
            session.add(
                StrategyInstance(
                    user_id=user.id,
                    strategy_version_id=version.id,
                    name="News EURUSD",
                    params={},
                    symbols=["EURUSD"],
                    timeframe="M15",
                    status="active",
                    mode="paper",
                )
            )
            session.add_all(
                [
                    NewsEventRecord(
                        event_id="usd-cpi",
                        time_utc=NOW + timedelta(hours=1),
                        currency="USD",
                        impact="high",
                        title="US CPI",
                        fetched_at=NOW,
                    ),
                    NewsEventRecord(
                        event_id="jpy-gdp",
                        time_utc=NOW + timedelta(hours=2),
                        currency="JPY",
                        impact="medium",
                        title="JP GDP",
                        fetched_at=NOW,
                    ),
                    NewsSyncState(
                        id=1,
                        last_attempt_at=datetime.now(UTC),
                        last_success_at=datetime.now(UTC),
                        last_error=None,
                        status="healthy",
                    ),
                ]
            )
            await session.commit()
            return str(user.id)
    finally:
        await engine.dispose()


def test_news_list_marks_affects_and_filters() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    asyncio.run(clear(url))
    user_id = asyncio.run(seed(url))
    token = create_access_token(user_id, JWT_SECRET)

    try:
        window = {
            "from": NOW.isoformat(),
            "to": (NOW + timedelta(days=1)).isoformat(),
        }
        with TestClient(create_app(settings(url))) as client:
            listed = client.get("/api/v1/news", params=window, headers=auth(token))
            assert listed.status_code == 200
            items = listed.json()["items"]
            assert [item["currency"] for item in items] == ["USD", "JPY"]
            assert [item["affects"] for item in items] == [True, False]

            filtered = client.get(
                "/api/v1/news",
                params={**window, "currency": "usd", "affects_only": "true"},
                headers=auth(token),
            )
            assert [item["title"] for item in filtered.json()["items"]] == ["US CPI"]

            health = client.get("/api/v1/news/health", headers=auth(token))
            assert health.status_code == 200
            assert health.json()["status"] == "healthy"
            assert health.json()["event_count"] == 2
    finally:
        asyncio.run(clear(url))
