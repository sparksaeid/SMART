"""Integration tests for the published strategy catalog API."""

# ruff: noqa: RUF001 - Persian changelog/disclaimer fixtures are intentional.

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.user import User
from smart_core.config import Settings
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
TELEGRAM_ID = 7101
CHANGELOG_FA = "## 1.0.0\n\n- انتشار آزمایشی."
SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "lookback": {
            "type": "integer",
            "x-ui": "number",
            "x-i18n": {
                "en": {"title": "Lookback", "description": "Bars."},
                "fa": {"title": "بازه", "description": "کندل‌ها."},
            },
        }
    },
}


class IntegrationSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def settings(database_url: str) -> IntegrationSettings:
    return IntegrationSettings.model_validate(
        {
            "app_env": "dev",
            "database_url": database_url,
            "jwt_secret": JWT_SECRET,
            "telegram_bot_token": BOT_TOKEN,
        }
    )


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def upgrade(url: str) -> None:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")


async def seed_strategy(url: str, key: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            strategy = Strategy(
                key=key, name="Test Smart", description="Deterministic test strategy."
            )
            session.add(strategy)
            await session.flush()
            common = {
                "strategy_id": strategy.id,
                "changelog_en": "## 1.0.0\n\n- Initial.",
                "changelog_fa": CHANGELOG_FA,
                "params_schema": SCHEMA,
                "defaults": {"lookback": 20},
                "min_engine_version": "1.0.0",
                "content_hash": "sha256:" + "a" * 64,
            }
            session.add_all(
                [
                    StrategyVersion(
                        **common,
                        version="1.0.0",
                        status="published",
                        published_at=datetime(2026, 12, 6, 12, 0, tzinfo=UTC),
                    ),
                    StrategyVersion(**common, version="1.1.0", status="draft"),
                ]
            )
            await session.commit()
    finally:
        await engine.dispose()


async def create_user(url: str) -> str:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = User(telegram_id=TELEGRAM_ID, username="catalog", language="en")
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return str(user.id)
    finally:
        await engine.dispose()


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


def prepare(url: str) -> tuple[str, str]:
    upgrade(url)
    asyncio.run(delete_user(url))
    key = f"test_{uuid4().hex[:8]}"
    asyncio.run(seed_strategy(url, key))
    user_id = asyncio.run(create_user(url))
    return key, create_access_token(user_id, JWT_SECRET)


def test_catalog_requires_auth_and_hides_drafts() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    key, token = prepare(url)

    try:
        with TestClient(create_app(settings(url))) as client:
            assert client.get("/api/v1/strategies").status_code == 401
            response = client.get("/api/v1/strategies", headers=auth(token))
            assert response.status_code == 200
            items = response.json()["items"]
            matching = [item for item in items if item["key"] == key]
            assert [item["version"] for item in matching] == ["1.0.0"]
            assert matching[0]["name"] == "Test Smart"
    finally:
        asyncio.run(delete_user(url))


def test_detail_includes_changelog_schema_and_disclaimer() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    key, token = prepare(url)

    try:
        with TestClient(create_app(settings(url))) as client:
            response = client.get(f"/api/v1/strategies/{key}?language=fa", headers=auth(token))
            assert response.status_code == 200
            body = response.json()
            assert body["latest"]["changelog"]["fa"] == CHANGELOG_FA
            assert body["latest"]["params_schema"] == SCHEMA
            assert body["latest"]["defaults"] == {"lookback": 20}
            assert "افشای ریسک" in body["latest"]["disclaimer"]
            assert [item["version"] for item in body["versions"]] == ["1.0.0"]
    finally:
        asyncio.run(delete_user(url))


def test_version_endpoint_returns_published_only() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    key, token = prepare(url)

    try:
        with TestClient(create_app(settings(url))) as client:
            published = client.get(
                f"/api/v1/strategies/{key}/versions/1.0.0?language=en",
                headers=auth(token),
            )
            assert published.status_code == 200
            assert published.json()["params_schema"] == SCHEMA
            assert "Risk Disclosure" in published.json()["disclaimer"]

            draft = client.get(f"/api/v1/strategies/{key}/versions/1.1.0", headers=auth(token))
            assert draft.status_code == 404
            missing = client.get("/api/v1/strategies/unknown", headers=auth(token))
            assert missing.status_code == 404
            invalid = client.get(f"/api/v1/strategies/{key}?language=de", headers=auth(token))
            assert invalid.status_code == 422
    finally:
        asyncio.run(delete_user(url))
