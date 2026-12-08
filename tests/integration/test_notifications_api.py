"""Integration tests for notifications, read state and preferences."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime, time

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.user import User
from smart_api.notifications.service import create_notification
from smart_api.notifications.types import NotificationType
from smart_api.repositories.base import TenantContext
from smart_api.repositories.settings import UserSettingsRepository
from smart_core.config import Settings
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
TEST_IDS = [3001, 3002]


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


async def _seed(database_url: str, telegram_id: int) -> dict[str, str | bool]:
    engine = create_async_engine(database_url, poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with session_factory() as session:
            user = await session.scalar(select(User).where(User.telegram_id == telegram_id))
            assert user is not None
            user.timezone = "Asia/Tehran"
            await session.commit()

            tenant = TenantContext(user_id=user.id)
            settings = await UserSettingsRepository(session, tenant).get_or_create()
            settings.notification_types = {NotificationType.BACKTEST_FINISHED.value: False}
            settings.quiet_hours_enabled = True
            settings.quiet_hours_start = time(22, 0)
            settings.quiet_hours_end = time(7, 0)
            await session.commit()

            immediate = await create_notification(
                session,
                tenant,
                notification_type=NotificationType.POSITION_OPENED,
                payload={"symbol": "EURUSD"},
                timezone_name="Asia/Tehran",
                now=datetime(2026, 12, 5, 12, 0, tzinfo=UTC),
            )
            suppressed = await create_notification(
                session,
                tenant,
                notification_type=NotificationType.BACKTEST_FINISHED,
                timezone_name="Asia/Tehran",
                now=datetime(2026, 12, 5, 12, 0, tzinfo=UTC),
            )
            deferred = await create_notification(
                session,
                tenant,
                notification_type=NotificationType.ADMIN_BROADCAST,
                payload={"message": "maintenance"},
                timezone_name="Asia/Tehran",
                now=datetime(2026, 12, 5, 20, 0, tzinfo=UTC),
            )
            critical = await create_notification(
                session,
                tenant,
                notification_type=NotificationType.RISK_GUARD_TRIGGERED,
                timezone_name="Asia/Tehran",
                now=datetime(2026, 12, 5, 20, 0, tzinfo=UTC),
            )

            assert immediate.notification is not None
            assert suppressed.notification is None
            assert deferred.notification is not None
            assert deferred.notification.deliver_after is not None
            assert critical.notification is not None
            return {
                "immediate_id": str(immediate.notification.id),
                "deferred_id": str(deferred.notification.id),
                "critical_id": str(critical.notification.id),
                "deferred_after": deferred.notification.deliver_after.isoformat(),
            }
    finally:
        await engine.dispose()


def test_notification_center_and_preferences() -> None:
    database_url = os.environ.get("SMART_DATABASE_URL")
    if not database_url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")

    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "head")
    asyncio.run(_delete_users(database_url, TEST_IDS))

    user_a_id = asyncio.run(_create_user(database_url, 3001, "notify_a"))
    user_b_id = asyncio.run(_create_user(database_url, 3002, "notify_b"))
    seeded = asyncio.run(_seed(database_url, 3001))
    token_a = create_access_token(user_a_id, JWT_SECRET)
    token_b = create_access_token(user_b_id, JWT_SECRET)

    app = create_app(_settings(database_url))
    try:
        with TestClient(app) as client:
            preferences = client.get("/api/v1/notifications/preferences", headers=_auth(token_a))
            assert preferences.status_code == 200
            body = preferences.json()
            assert len(body["types"]) == 14
            assert body["types"]["backtest_finished"] is False
            assert body["quiet_hours_enabled"] is True
            assert body["quiet_hours_start"] == "22:00"
            assert body["quiet_hours_end"] == "07:00"

            listing = client.get("/api/v1/notifications", headers=_auth(token_a))
            assert listing.status_code == 200
            payload = listing.json()
            assert payload["unread_count"] == 3
            types = {item["type"] for item in payload["items"]}
            assert types == {"position_opened", "admin_broadcast", "risk_guard_triggered"}

            deferred = next(item for item in payload["items"] if item["type"] == "admin_broadcast")
            assert deferred["deliver_after"].startswith("2026-12-06T03:30")

            other = client.get("/api/v1/notifications", headers=_auth(token_b))
            assert other.json()["items"] == []
            assert other.json()["unread_count"] == 0

            cross_tenant = client.post(
                f"/api/v1/notifications/{seeded['immediate_id']}/read",
                headers=_auth(token_b),
            )
            assert cross_tenant.status_code == 404

            marked = client.post(
                f"/api/v1/notifications/{seeded['immediate_id']}/read",
                headers=_auth(token_a),
            )
            assert marked.status_code == 200
            assert marked.json()["read_at"] is not None
            after_mark = client.get("/api/v1/notifications", headers=_auth(token_a))
            assert after_mark.json()["unread_count"] == 2

            all_read = client.post("/api/v1/notifications/read-all", headers=_auth(token_a))
            assert all_read.status_code == 200
            assert all_read.json()["updated"] == 2
            final = client.get("/api/v1/notifications", headers=_auth(token_a))
            assert final.json()["unread_count"] == 0

            updated = client.patch(
                "/api/v1/notifications/preferences",
                headers=_auth(token_a),
                json={"types": {"backtest_finished": True}},
            )
            assert updated.status_code == 200
            assert updated.json()["types"]["backtest_finished"] is True

            bad_type = client.patch(
                "/api/v1/notifications/preferences",
                headers=_auth(token_a),
                json={"types": {"not_a_type": True}},
            )
            assert bad_type.status_code == 422

            missing_times = client.patch(
                "/api/v1/notifications/preferences",
                headers=_auth(token_b),
                json={"quiet_hours_enabled": True},
            )
            assert missing_times.status_code == 422

            times = client.patch(
                "/api/v1/notifications/preferences",
                headers=_auth(token_b),
                json={"quiet_hours_start": "22:00", "quiet_hours_end": "07:00"},
            )
            assert times.status_code == 200
            enabled = client.patch(
                "/api/v1/notifications/preferences",
                headers=_auth(token_b),
                json={"quiet_hours_enabled": True},
            )
            assert enabled.status_code == 200
            assert enabled.json()["quiet_hours_enabled"] is True

            same_times = client.patch(
                "/api/v1/notifications/preferences",
                headers=_auth(token_a),
                json={"quiet_hours_start": "08:00", "quiet_hours_end": "08:00"},
            )
            assert same_times.status_code == 422

            assert client.get("/api/v1/notifications").status_code == 401
    finally:
        asyncio.run(_delete_users(database_url, TEST_IDS))
