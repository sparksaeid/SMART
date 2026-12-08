"""Admin broadcast preview, targeting and bot delivery."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.audit import AuditLog
from smart_api.models.notification import Notification
from smart_api.models.platform_flags import PlatformFlags
from smart_api.models.user import User
from smart_bot.delivery import deliver_due
from smart_core.config import Settings
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
ADMIN_ID = 9501
USER_EN = 9502
USER_FA = 9503
USER_OFF = 9504
NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
BODY = {
    "title_en": "Scheduled maintenance",
    "title_fa": "نگهداری برنامه‌ریزی‌شده",
    "body_en": "The app is read-only for 30 minutes.",
    "body_fa": "برنامه تا ۳۰ دقیقه فقط‌خواندنی است.",
}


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


def database_url() -> str:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    return url


def upgrade(url: str) -> None:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")


async def cleanup(url: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            await session.execute(
                delete(User).where(User.telegram_id.in_((ADMIN_ID, USER_EN, USER_FA, USER_OFF)))
            )
            await session.execute(delete(PlatformFlags))
            await session.commit()
    finally:
        await engine.dispose()


async def seed(url: str) -> tuple[str, str, str, str, str]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            admin = User(
                telegram_id=ADMIN_ID,
                username="broadcast_admin",
                language="en",
                role="admin",
            )
            one = User(
                telegram_id=USER_EN,
                username="broadcast_en",
                language="en",
                timezone="UTC",
            )
            two = User(
                telegram_id=USER_FA,
                username="broadcast_fa",
                language="fa",
                timezone="Asia/Tehran",
            )
            off = User(
                telegram_id=USER_OFF,
                username="broadcast_off",
                language="en",
                status="suspended",
            )
            session.add_all([admin, one, two, off])
            await session.commit()
            return (
                str(one.id),
                str(two.id),
                create_access_token(str(admin.id), JWT_SECRET),
                create_access_token(str(one.id), JWT_SECRET),
                create_access_token(str(two.id), JWT_SECRET),
            )
    finally:
        await engine.dispose()


async def audit_rows(url: str, action: str) -> list[AuditLog]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            return list(
                (await session.scalars(select(AuditLog).where(AuditLog.action == action))).all()
            )
    finally:
        await engine.dispose()


async def notifications(url: str) -> list[Notification]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            return list(
                (
                    await session.scalars(
                        select(Notification).where(Notification.type == "admin_broadcast")
                    )
                ).all()
            )
    finally:
        await engine.dispose()


class FakeSender:
    def __init__(self) -> None:
        self.sent: list[tuple[int, str, str]] = []

    async def send(
        self,
        chat_id: int,
        text: str,
        button_text: str,
        url: str,
    ) -> None:
        self.sent.append((chat_id, text, url))


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_broadcast_preview_send_and_delivery() -> None:
    url = database_url()
    upgrade(url)
    asyncio.run(cleanup(url))
    one, two, admin_token, one_token, two_token = asyncio.run(seed(url))

    try:
        with TestClient(create_app(settings(url))) as client:
            assert (
                client.post(
                    "/api/v1/admin/broadcast/preview",
                    json=BODY,
                    headers=auth(one_token),
                ).status_code
                == 403
            )
            preview = client.post(
                "/api/v1/admin/broadcast/preview",
                json={**BODY, "target": "ids", "user_ids": [one, two]},
                headers=auth(admin_token),
            )
            assert preview.status_code == 200
            assert preview.json()["targeted"] == 2
            assert {item["language"] for item in preview.json()["sample"]} == {"en", "fa"}

            targeted = client.post(
                "/api/v1/admin/broadcast/preview",
                json={**BODY, "target": "ids", "user_ids": [one]},
                headers=auth(admin_token),
            )
            assert targeted.json()["targeted"] == 1
            assert targeted.json()["sample"][0]["user_id"] == one

            invalid = client.post(
                "/api/v1/admin/broadcast/preview",
                json={**BODY, "target": "ids"},
                headers=auth(admin_token),
            )
            assert invalid.status_code == 422

            sent = client.post(
                "/api/v1/admin/broadcast",
                json={**BODY, "target": "ids", "user_ids": [one, two]},
                headers=auth(admin_token),
            )
            assert sent.status_code == 200
            result = sent.json()
            assert result["targeted"] == 2
            assert result["queued"] == 2
            assert result["suppressed"] == 0

        rows = asyncio.run(notifications(url))
        assert len(rows) == 2
        assert all(row.delivered_at is None for row in rows)
        assert rows[0].payload["title_fa"] == BODY["title_fa"]

        sender = FakeSender()
        stats = asyncio.run(
            deliver_due(
                url,
                sender,
                url="https://smart.example",
                now=NOW,
            )
        )
        assert stats.sent == 2
        assert stats.failed == 0
        assert {item[0] for item in sender.sent} == {USER_EN, USER_FA}
        assert any("Scheduled maintenance" in item[1] for item in sender.sent)
        assert any("نگهداری" in item[1] for item in sender.sent)

        delivered = asyncio.run(notifications(url))
        assert all(row.delivered_at is not None for row in delivered)
        assert asyncio.run(audit_rows(url, "admin.broadcast_sent"))
        assert two_token
        assert two
    finally:
        asyncio.run(cleanup(url))
