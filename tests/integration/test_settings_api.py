"""Integration tests for settings, export and account deletion."""

from __future__ import annotations

import asyncio
import io
import json
import os
import zipfile
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.consent import Consent
from smart_api.models.notification import Notification
from smart_api.models.user import User
from smart_core import __version__
from smart_core.config import Settings
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
TEST_IDS = [4001, 4002]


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


async def _seed_owned_rows(database_url: str, telegram_id: int) -> None:
    engine = create_async_engine(database_url, poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with session_factory() as session:
            user = await session.scalar(select(User).where(User.telegram_id == telegram_id))
            assert user is not None
            session.add(
                Consent(
                    user_id=user.id,
                    kind="risk_disclosure",
                    version="1.0.0",
                    text_hash="a" * 64,
                    language="en",
                )
            )
            session.add(
                Notification(
                    user_id=user.id,
                    type="position_opened",
                    payload={"symbol": "EURUSD", "owner": f"canary-{telegram_id}"},
                )
            )
            await session.commit()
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


async def _user_state(database_url: str, telegram_id: int) -> tuple[str, str | None]:
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            result = await connection.execute(
                text("SELECT status, username FROM users WHERE telegram_id = :telegram_id"),
                {"telegram_id": telegram_id},
            )
            row = result.one()
            return str(row.status), row.username
    finally:
        await engine.dispose()


async def _audit_actions(database_url: str, actor_id: str) -> set[str]:
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            result = await connection.execute(
                text("SELECT DISTINCT action FROM audit_log WHERE actor_id = :actor_id"),
                {"actor_id": UUID(actor_id)},
            )
            return {str(row.action) for row in result}
    finally:
        await engine.dispose()


async def _owned_counts(database_url: str, telegram_id: int) -> tuple[int, int, int]:
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            result = await connection.execute(
                text(
                    "SELECT "
                    "(SELECT count(*) FROM consents c JOIN users u ON u.id = c.user_id "
                    " WHERE u.telegram_id = :telegram_id), "
                    "(SELECT count(*) FROM notifications n JOIN users u ON u.id = n.user_id "
                    " WHERE u.telegram_id = :telegram_id), "
                    "(SELECT count(*) FROM user_settings s JOIN users u ON u.id = s.user_id "
                    " WHERE u.telegram_id = :telegram_id)"
                ),
                {"telegram_id": telegram_id},
            )
            consents, notifications, settings = result.one()
            return int(consents), int(notifications), int(settings)
    finally:
        await engine.dispose()


def test_settings_export_and_delete_flow() -> None:
    database_url = os.environ.get("SMART_DATABASE_URL")
    if not database_url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")

    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "head")
    asyncio.run(_delete_users(database_url, TEST_IDS))

    user_a_id = asyncio.run(_create_user(database_url, 4001, "settings_a"))
    user_b_id = asyncio.run(_create_user(database_url, 4002, "settings_b"))
    asyncio.run(_seed_owned_rows(database_url, 4001))
    asyncio.run(_seed_owned_rows(database_url, 4002))
    token_a = create_access_token(user_a_id, JWT_SECRET)
    token_b = create_access_token(user_b_id, JWT_SECRET)

    app = create_app(_settings(database_url))
    try:
        with TestClient(app) as client:
            settings = client.get("/api/v1/settings", headers=_auth(token_a))
            assert settings.status_code == 200
            body = settings.json()
            assert body["language"] == "en"
            assert body["timezone"] == "UTC"
            assert body["theme"] == "auto"
            assert body["haptics_enabled"] is True
            assert body["number_format"] == "locale"
            assert len(body["notifications"]["types"]) == 14

            updated = client.patch(
                "/api/v1/settings",
                headers=_auth(token_a),
                json={
                    "language": "fa",
                    "timezone": "Asia/Tehran",
                    "theme": "dark",
                    "haptics_enabled": False,
                    "number_format": "latin",
                },
            )
            assert updated.status_code == 200
            assert updated.json()["language"] == "fa"
            assert updated.json()["timezone"] == "Asia/Tehran"
            assert updated.json()["theme"] == "dark"
            assert updated.json()["haptics_enabled"] is False
            assert updated.json()["number_format"] == "latin"

            persisted = client.get("/api/v1/settings", headers=_auth(token_a))
            assert persisted.json()["timezone"] == "Asia/Tehran"
            assert persisted.json()["number_format"] == "latin"

            other = client.get("/api/v1/settings", headers=_auth(token_b))
            assert other.json()["language"] == "en"
            assert other.json()["timezone"] == "UTC"
            assert other.json()["haptics_enabled"] is True

            assert (
                client.patch(
                    "/api/v1/settings",
                    headers=_auth(token_a),
                    json={"timezone": "Not/AZone"},
                ).status_code
                == 422
            )
            assert (
                client.patch(
                    "/api/v1/settings",
                    headers=_auth(token_a),
                    json={"theme": "sepia"},
                ).status_code
                == 422
            )
            assert (
                client.patch(
                    "/api/v1/settings",
                    headers=_auth(token_a),
                    json={"number_format": "roman"},
                ).status_code
                == 422
            )

            about = client.get("/api/v1/settings/about")
            assert about.status_code == 200
            assert about.json()["version"] == __version__
            about_fa = client.get("/api/v1/settings/about?language=fa")
            assert about_fa.status_code == 200
            assert "مشاور مالی" in about_fa.json()["legal"]

            export_json = client.post(
                "/api/v1/me/export",
                headers=_auth(token_a),
                json={"format": "json"},
            )
            assert export_json.status_code == 200
            assert export_json.headers["content-type"].startswith("application/json")
            exported = json.loads(export_json.text)
            assert exported["user"]["telegram_id"] == 4001
            assert exported["consents"][0]["version"] == "1.0.0"
            assert exported["notifications"][0]["type"] == "position_opened"
            assert "canary-4001" in export_json.text
            assert "canary-4002" not in export_json.text

            export_csv = client.post(
                "/api/v1/me/export",
                headers=_auth(token_a),
                json={"format": "csv"},
            )
            assert export_csv.status_code == 200
            assert export_csv.headers["content-type"].startswith("application/zip")
            with zipfile.ZipFile(io.BytesIO(export_csv.content)) as archive:
                assert set(archive.namelist()) == {
                    "user.csv",
                    "consents.csv",
                    "notifications.csv",
                    "settings.csv",
                    "accounts.csv",
                    "instances.csv",
                    "backtests.csv",
                    "limits.csv",
                }
                user_csv = archive.read("user.csv").decode("utf-8-sig")
                assert "4001" in user_csv
                assert "4002" not in user_csv
                notifications_csv = archive.read("notifications.csv").decode("utf-8-sig")
                assert "canary-4001" in notifications_csv
                assert "canary-4002" not in notifications_csv

            wrong_confirm = client.request(
                "DELETE",
                "/api/v1/me",
                headers=_auth(token_a),
                json={"confirm": "delete"},
            )
            assert wrong_confirm.status_code == 422

            deleted = client.request(
                "DELETE",
                "/api/v1/me",
                headers=_auth(token_a),
                json={"confirm": "DELETE"},
            )
            assert deleted.status_code == 204
            assert client.get("/api/v1/me", headers=_auth(token_a)).status_code == 403
            assert client.get("/api/v1/settings", headers=_auth(token_a)).status_code == 403
            assert client.get("/api/v1/me", headers=_auth(token_b)).status_code == 200

            status, username = asyncio.run(_user_state(database_url, 4001))
            assert status == "deleted"
            assert username is None
            assert asyncio.run(_owned_counts(database_url, 4001)) == (0, 0, 0)

            actions = asyncio.run(_audit_actions(database_url, user_a_id))
            assert {"settings.updated", "account.exported", "account.deleted"} <= actions
    finally:
        asyncio.run(_delete_users(database_url, TEST_IDS))
