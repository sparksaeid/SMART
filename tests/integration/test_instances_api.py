"""Strategy instance draft creation, listing and tenant isolation."""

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
USER_A = 7201
USER_B = 7202
SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["lookback"],
    "properties": {
        "lookback": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20},
        "enabled": {"type": "boolean", "default": True},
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
            strategy = Strategy(key=key, name="Test Smart", description="Instance test.")
            session.add(strategy)
            await session.flush()
            common = {
                "strategy_id": strategy.id,
                "changelog_en": "Initial.",
                "changelog_fa": "اولیه.",
                "params_schema": SCHEMA,
                "defaults": {"lookback": 20, "enabled": True},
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


async def create_user(url: str, telegram_id: int) -> str:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = User(telegram_id=telegram_id, username=f"instances_{telegram_id}", language="en")
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return str(user.id)
    finally:
        await engine.dispose()


async def delete_users(url: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM users WHERE telegram_id IN (:a, :b)"),
                {"a": USER_A, "b": USER_B},
            )
    finally:
        await engine.dispose()


def prepare(url: str) -> tuple[str, str, str]:
    upgrade(url)
    asyncio.run(delete_users(url))
    key = f"test_{uuid4().hex[:8]}"
    asyncio.run(seed_strategy(url, key))
    user_a = asyncio.run(create_user(url, USER_A))
    user_b = asyncio.run(create_user(url, USER_B))
    return key, create_access_token(user_a, JWT_SECRET), create_access_token(user_b, JWT_SECRET)


def payload(key: str, version: str = "1.0.0", **overrides: Any) -> dict[str, Any]:
    return {
        "strategy_key": key,
        "version": version,
        "params": {"lookback": 30},
        "symbols": ["eurusd"],
        "timeframe": "M15",
        **overrides,
    }


def test_create_list_and_get_a_draft_instance() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    key, token, _ = prepare(url)

    try:
        with TestClient(create_app(settings(url))) as client:
            created = client.post("/api/v1/instances", json=payload(key), headers=auth(token))
            assert created.status_code == 201
            body = created.json()
            assert body["status"] == "draft"
            assert body["name"] == "Test Smart 1.0.0"
            assert body["symbols"] == ["EURUSD"]
            assert body["timeframe"] == "M15"
            assert body["params"] == {"lookback": 30, "enabled": True}

            listed = client.get("/api/v1/instances", headers=auth(token))
            assert listed.status_code == 200
            assert [item["id"] for item in listed.json()["items"]] == [body["id"]]

            fetched = client.get(f"/api/v1/instances/{body['id']}", headers=auth(token))
            assert fetched.status_code == 200
            assert fetched.json()["version"] == "1.0.0"

            draft = client.post(
                "/api/v1/instances",
                json=payload(key, "1.1.0"),
                headers=auth(token),
            )
            assert draft.status_code == 404

            invalid = client.post(
                "/api/v1/instances",
                json=payload(key, params={"lookback": 0}),
                headers=auth(token),
            )
            assert invalid.status_code == 422
            assert invalid.json()["error"]["details"]["fields"]["lookback"] == "minimum"

            unknown = client.post(
                "/api/v1/instances",
                json=payload(key, params={"lookback": 10, "bogus": 1}),
                headers=auth(token),
            )
            assert unknown.status_code == 422
            assert unknown.json()["error"]["details"]["fields"]["bogus"] == "unknown"
    finally:
        asyncio.run(delete_users(url))


def test_instances_are_scoped_to_the_tenant() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    key, token_a, token_b = prepare(url)

    try:
        with TestClient(create_app(settings(url))) as client:
            created = client.post("/api/v1/instances", json=payload(key), headers=auth(token_a))
            assert created.status_code == 201
            instance_id = created.json()["id"]

            other = client.get(f"/api/v1/instances/{instance_id}", headers=auth(token_b))
            assert other.status_code == 404
            listed = client.get("/api/v1/instances", headers=auth(token_b))
            assert listed.status_code == 200
            assert listed.json()["items"] == []
    finally:
        asyncio.run(delete_users(url))
