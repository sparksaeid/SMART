"""Integration test for the Telegram auth endpoint."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import time
from urllib.parse import urlencode
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import decode_access_token
from smart_api.main import create_app
from smart_core.config import Settings
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

BOT_TOKEN = "123456:test-token"
JWT_SECRET = "s" * 32
TEST_IDS = [42, 43, 44]


class IntegrationSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def make_init_data(
    telegram_id: int,
    *,
    auth_date: int | None = None,
    tamper: bool = False,
) -> str:
    user = {
        "id": telegram_id,
        "first_name": "Test",
        "username": f"user{telegram_id}",
        "language_code": "fa",
    }
    payload = {
        "auth_date": str(int(time.time()) if auth_date is None else auth_date),
        "query_id": f"query-{telegram_id}",
        "user": json.dumps(user, separators=(",", ":")),
    }
    check_string = "\n".join(f"{key}={value}" for key, value in sorted(payload.items()))
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    payload["hash"] = hmac.new(
        secret,
        check_string.encode(),
        hashlib.sha256,
    ).hexdigest()

    if tamper:
        payload["user"] = json.dumps(
            {**user, "id": telegram_id + 1_000},
            separators=(",", ":"),
        )
    return urlencode(payload)


async def _delete_users(url: str, telegram_ids: list[int]) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            for telegram_id in telegram_ids:
                await connection.execute(
                    text("DELETE FROM users WHERE telegram_id = :telegram_id"),
                    {"telegram_id": telegram_id},
                )
    finally:
        await engine.dispose()


async def _audit_actions(url: str, actor_id: str) -> set[str]:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            result = await connection.execute(
                text("SELECT DISTINCT action FROM audit_log WHERE actor_id = :actor_id"),
                {"actor_id": UUID(actor_id)},
            )
            return {str(row.action) for row in result}
    finally:
        await engine.dispose()


async def _user_count(url: str, telegram_id: int) -> int:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            result = await connection.execute(
                text("SELECT count(*) FROM users WHERE telegram_id = :telegram_id"),
                {"telegram_id": telegram_id},
            )
            return int(result.scalar_one())
    finally:
        await engine.dispose()


def test_telegram_auth_flow() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")

    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    asyncio.run(_delete_users(url, TEST_IDS))

    settings = IntegrationSettings.model_validate(
        {
            "app_env": "dev",
            "database_url": url,
            "jwt_secret": JWT_SECRET,
            "telegram_bot_token": BOT_TOKEN,
        }
    )
    app = create_app(settings)

    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/auth/telegram",
                json={"init_data": make_init_data(42)},
            )
            assert response.status_code == 200
            assert response.headers["X-Request-ID"]
            body = response.json()
            assert body["token_type"] == "bearer"
            assert body["expires_in"] == 900
            assert body["user"]["telegram_id"] == 42
            assert body["user"]["language"] == "fa"
            assert body["user"]["role"] == "user"

            claims = decode_access_token(body["access_token"], JWT_SECRET)
            assert claims.subject == body["user"]["id"]

            again = client.post(
                "/api/v1/auth/telegram",
                json={"init_data": make_init_data(42)},
            )
            assert again.status_code == 200
            assert again.json()["user"]["id"] == body["user"]["id"]

            tampered = client.post(
                "/api/v1/auth/telegram",
                json={"init_data": make_init_data(43, tamper=True)},
            )
            assert tampered.status_code == 401
            assert tampered.json()["error"]["code"] == "unauthorized"
            assert tampered.json()["error"]["request_id"]

            expired = client.post(
                "/api/v1/auth/telegram",
                json={
                    "init_data": make_init_data(
                        44,
                        auth_date=int(time.time()) - 90_000,
                    )
                },
            )
            assert expired.status_code == 401
            assert expired.json()["error"]["details"]["reason"] == "expired"

            invalid = client.post("/api/v1/auth/telegram", json={})
            assert invalid.status_code == 422
            assert invalid.json()["error"]["code"] == "validation_error"

            health = client.get("/healthz")
            assert health.status_code == 200
            assert health.json()["status"] == "ok"

            actions = asyncio.run(_audit_actions(url, body["user"]["id"]))
            assert "auth.login" in actions
    finally:
        asyncio.run(_delete_users(url, TEST_IDS))

    assert asyncio.run(_user_count(url, 42)) == 0
    assert asyncio.run(_user_count(url, 43)) == 0
    assert asyncio.run(_user_count(url, 44)) == 0
