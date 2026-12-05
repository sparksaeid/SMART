"""Tenant-isolation (IDOR) tests for authenticated endpoints."""

from __future__ import annotations

import asyncio
import os
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.user import User
from smart_core.config import Settings
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
TEST_IDS = [1001, 1002]

# Add every new /api/.../{parameter} route here with its cross-tenant case below.
KNOWN_IDOR_CASES: dict[str, str] = {
    "/api/v1/notifications/{notification_id}/read": "notification",
}


class IntegrationSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def _settings(database_url: str) -> IntegrationSettings:
    return IntegrationSettings.model_validate(
        {
            "app_env": "dev",
            "database_url": database_url,
            "jwt_secret": JWT_SECRET,
            "telegram_bot_token": BOT_TOKEN,
        }
    )


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _create_user(database_url: str, telegram_id: int, username: str) -> str:
    engine = create_async_engine(database_url, poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with session_factory() as session:
            user = User(telegram_id=telegram_id, username=username, language="en")
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return str(user.id)
    finally:
        await engine.dispose()


async def _create_notification(database_url: str, user_id: str) -> str:
    notification_id = uuid4()
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO notifications "
                    "(id, user_id, type, payload, created_at, updated_at) "
                    "VALUES (:id, :user_id, 'position_opened', '{}'::jsonb, now(), now())"
                ),
                {"id": notification_id, "user_id": UUID(user_id)},
            )
    finally:
        await engine.dispose()
    return str(notification_id)


async def _set_status(database_url: str, telegram_id: int, status: str) -> None:
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text("UPDATE users SET status = :status WHERE telegram_id = :telegram_id"),
                {"status": status, "telegram_id": telegram_id},
            )
    finally:
        await engine.dispose()


async def _delete_users(database_url: str, telegram_ids: list[int]) -> None:
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            for telegram_id in telegram_ids:
                await connection.execute(
                    text("DELETE FROM users WHERE telegram_id = :telegram_id"),
                    {"telegram_id": telegram_id},
                )
    finally:
        await engine.dispose()


def test_current_user_cannot_be_overridden() -> None:
    database_url = os.environ.get("SMART_DATABASE_URL")
    if not database_url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")

    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "head")
    asyncio.run(_delete_users(database_url, TEST_IDS))

    user_a_id = asyncio.run(_create_user(database_url, 1001, "alice"))
    user_b_id = asyncio.run(_create_user(database_url, 1002, "bob"))
    token_a = create_access_token(UUID(user_a_id), JWT_SECRET)
    token_b = create_access_token(UUID(user_b_id), JWT_SECRET)

    app = create_app(_settings(database_url))
    try:
        with TestClient(app) as client:
            response_a = client.get("/api/v1/me", headers=_auth(token_a))
            assert response_a.status_code == 200
            assert response_a.json()["id"] == user_a_id

            response_b = client.get("/api/v1/me", headers=_auth(token_b))
            assert response_b.status_code == 200
            assert response_b.json()["id"] == user_b_id

            # A client-supplied tenant hint must never change the authenticated identity.
            override = client.get(
                f"/api/v1/me?user_id={user_b_id}",
                headers={**_auth(token_a), "X-User-ID": user_b_id},
            )
            assert override.status_code == 200
            assert override.json()["id"] == user_a_id

            missing = client.get("/api/v1/me")
            assert missing.status_code == 401
            assert missing.json()["error"]["code"] == "unauthorized"

            invalid = client.get("/api/v1/me", headers=_auth("not-a-token"))
            assert invalid.status_code == 401

            unknown = client.get(
                "/api/v1/me",
                headers=_auth(create_access_token(UUID(int=0), JWT_SECRET)),
            )
            assert unknown.status_code == 401

            notification_id = asyncio.run(_create_notification(database_url, user_a_id))
            cross_tenant = client.post(
                f"/api/v1/notifications/{notification_id}/read",
                headers=_auth(token_b),
            )
            assert cross_tenant.status_code == 404
            own_notification = client.post(
                f"/api/v1/notifications/{notification_id}/read",
                headers=_auth(token_a),
            )
            assert own_notification.status_code == 200

            asyncio.run(_set_status(database_url, 1001, "suspended"))
            suspended = client.get("/api/v1/me", headers=_auth(token_a))
            assert suspended.status_code == 403
    finally:
        asyncio.run(_delete_users(database_url, TEST_IDS))


def test_parameterized_api_routes_have_idor_cases() -> None:
    app = create_app(_settings("postgresql+asyncpg://smart:smart@localhost:5432/smart_test"))
    parameterized = {
        route.path
        for route in app.routes
        if isinstance(route, APIRoute) and route.path.startswith("/api/") and "{" in route.path
    }
    assert parameterized <= set(KNOWN_IDOR_CASES)
