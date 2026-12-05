"""Rate-limit, security-header, CORS and readiness tests."""

from __future__ import annotations

import asyncio
import os

import pytest
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from redis.asyncio import Redis
from smart_api.main import create_app
from smart_core.config import Settings

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
REDIS_URL = "redis://localhost:6379/15"


class HardeningSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def _settings(database_url: str) -> HardeningSettings:
    return HardeningSettings.model_validate(
        {
            "app_env": "dev",
            "database_url": database_url,
            "jwt_secret": JWT_SECRET,
            "telegram_bot_token": BOT_TOKEN,
            "redis_url": REDIS_URL,
            "cors_origins": "http://localhost:5173",
            "rate_limit_auth_per_minute": 2,
            "rate_limit_read_per_minute": 3,
            "rate_limit_write_per_minute": 2,
            "rate_limit_window_seconds": 60,
        }
    )


async def _flush_redis() -> None:
    client = Redis.from_url(REDIS_URL, decode_responses=True)
    try:
        await client.flushdb()
    finally:
        await client.aclose()


def _prepare() -> HardeningSettings:
    try:
        asyncio.run(_flush_redis())
    except Exception as exc:
        pytest.skip(f"Redis is not available: {exc}")
    return _settings(
        os.environ.get(
            "SMART_DATABASE_URL",
            "postgresql+asyncpg://smart:smart@localhost:5432/smart_test",
        )
    )


def test_auth_rate_limit_returns_429_with_retry_after() -> None:
    app = create_app(_prepare())

    with TestClient(app) as client:
        for _ in range(2):
            response = client.post("/api/v1/auth/telegram", json={})
            assert response.status_code == 422

        limited = client.post("/api/v1/auth/telegram", json={})
        assert limited.status_code == 429
        assert int(limited.headers["Retry-After"]) > 0
        assert limited.headers["X-Request-ID"]
        assert limited.headers["X-Content-Type-Options"] == "nosniff"
        assert limited.json()["error"]["code"] == "rate_limited"
        assert limited.json()["error"]["details"]["scope"] == "auth"


def test_identity_buckets_are_isolated_and_writes_are_stricter() -> None:
    app = create_app(_prepare())

    with TestClient(app) as client:
        for _ in range(3):
            response = client.get(
                "/api/v1/me",
                headers={"Authorization": "Bearer user-a"},
            )
            assert response.status_code == 401
        limited = client.get(
            "/api/v1/me",
            headers={"Authorization": "Bearer user-a"},
        )
        assert limited.status_code == 429
        assert limited.json()["error"]["details"]["scope"] == "read"

        other = client.get(
            "/api/v1/me",
            headers={"Authorization": "Bearer user-b"},
        )
        assert other.status_code == 401

        for _ in range(2):
            write_response = client.post(
                "/api/v1/me/export",
                headers={"Authorization": "Bearer user-c"},
                json={"format": "json"},
            )
            assert write_response.status_code == 401
        write_limited = client.post(
            "/api/v1/me/export",
            headers={"Authorization": "Bearer user-c"},
            json={"format": "json"},
        )
        assert write_limited.status_code == 429
        assert write_limited.json()["error"]["details"]["scope"] == "write"


def test_security_headers_and_cors() -> None:
    app = create_app(_prepare())

    with TestClient(app) as client:
        api_response = client.get("/api/v1/me")
        assert api_response.status_code == 401
        assert api_response.headers["X-Content-Type-Options"] == "nosniff"
        assert api_response.headers["X-Frame-Options"] == "DENY"
        assert api_response.headers["Referrer-Policy"] == "no-referrer"
        assert "camera=()" in api_response.headers["Permissions-Policy"]
        assert "default-src 'none'" in api_response.headers["Content-Security-Policy"]
        assert api_response.headers["Cache-Control"] == "no-store"
        assert "Strict-Transport-Security" in api_response.headers

        health = client.get("/healthz")
        assert health.status_code == 200
        assert health.headers["X-Content-Type-Options"] == "nosniff"

        preflight = client.options(
            "/api/v1/me",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert preflight.status_code == 200
        assert preflight.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_readyz_reports_database_readiness() -> None:
    database_url = os.environ.get("SMART_DATABASE_URL")
    if not database_url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")

    app = create_app(_settings(database_url))
    with TestClient(app) as client:
        ready = client.get("/readyz")
        assert ready.status_code == 200
        assert ready.json()["status"] == "ready"
