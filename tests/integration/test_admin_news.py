"""Admin news health, manual sync and CSV import."""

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
from smart_api.models.news import NewsEventRecord, NewsSyncState
from smart_api.models.user import User
from smart_core.config import Settings
from smart_news import NewsEvent, NewsProviderError
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
ADMIN_ID = 9201
USER_ID = 9202
EVENT_TIME = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
CSV = f"""time,currency,impact,title,forecast,previous,actual
{EVENT_TIME.isoformat()},USD,high,Non-Farm Payrolls,180K,175K,
2026-12-10T14:00:00+00:00,EUR,medium,ECB Speech,,,
"""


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
            await session.execute(delete(User).where(User.telegram_id.in_((ADMIN_ID, USER_ID))))
            await session.execute(delete(NewsEventRecord))
            await session.execute(delete(NewsSyncState))
            await session.commit()
    finally:
        await engine.dispose()


async def seed(url: str) -> tuple[str, str]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            admin = User(
                telegram_id=ADMIN_ID,
                username="news_admin",
                language="en",
                role="admin",
            )
            user = User(telegram_id=USER_ID, username="news_user", language="en")
            session.add_all([admin, user])
            await session.commit()
            return (
                create_access_token(str(admin.id), JWT_SECRET),
                create_access_token(str(user.id), JWT_SECRET),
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


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def events() -> tuple[NewsEvent, ...]:
    return (
        NewsEvent(
            event_id="event-one",
            time_utc=EVENT_TIME,
            currency="USD",
            impact="high",
            title="Non-Farm Payrolls",
            forecast="180K",
            previous="175K",
        ),
        NewsEvent(
            event_id="event-two",
            time_utc=datetime(2026, 12, 10, 14, 0, tzinfo=UTC),
            currency="EUR",
            impact="medium",
            title="ECB Speech",
        ),
    )


class FakeProvider:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail

    async def load(self) -> tuple[NewsEvent, ...]:
        if self.fail:
            raise NewsProviderError("feed unavailable")
        return events()


def test_news_sync_health_and_csv_import() -> None:
    url = database_url()
    upgrade(url)
    asyncio.run(cleanup(url))
    admin_token, user_token = asyncio.run(seed(url))
    app = create_app(settings(url), news_provider=FakeProvider())

    try:
        with TestClient(app) as client:
            assert (
                client.get("/api/v1/admin/news/health", headers=auth(user_token)).status_code == 403
            )
            before = client.get("/api/v1/admin/news/health", headers=auth(admin_token)).json()
            assert before["status"] == "degraded"
            assert before["provider"] == "forex_factory"
            assert before["event_count"] == 0

            synced = client.post("/api/v1/admin/news/sync", headers=auth(admin_token))
            assert synced.status_code == 200
            assert synced.json()["status"] == "healthy"
            assert synced.json()["inserted"] == 2

            after = client.get("/api/v1/admin/news/health", headers=auth(admin_token)).json()
            assert after["status"] == "healthy"
            assert after["event_count"] == 2
            assert after["last_success_at"]

            repeated = client.post("/api/v1/admin/news/sync", headers=auth(admin_token))
            assert repeated.json()["unchanged"] == 2
            assert repeated.json()["inserted"] == 0

            imported = client.post(
                "/api/v1/admin/news/import",
                json={"csv": CSV},
                headers=auth(admin_token),
            )
            assert imported.status_code == 200
            body = imported.json()
            assert body["rows"] == 2
            assert body["inserted"] == 2

            repeated_import = client.post(
                "/api/v1/admin/news/import",
                json={"csv": CSV},
                headers=auth(admin_token),
            )
            assert repeated_import.json()["unchanged"] == 2
            assert repeated_import.json()["inserted"] == 0

            invalid = client.post(
                "/api/v1/admin/news/import",
                json={"csv": "time,currency\n2026-01-01T00:00:00Z,USD\n"},
                headers=auth(admin_token),
            )
            assert invalid.status_code == 422

        assert asyncio.run(audit_rows(url, "admin.news_sync"))
        assert asyncio.run(audit_rows(url, "admin.news_import"))
    finally:
        asyncio.run(cleanup(url))


def test_failed_sync_is_reported_and_audited() -> None:
    url = database_url()
    upgrade(url)
    asyncio.run(cleanup(url))
    admin_token, _user_token = asyncio.run(seed(url))
    app = create_app(settings(url), news_provider=FakeProvider(fail=True))

    try:
        with TestClient(app) as client:
            failed = client.post("/api/v1/admin/news/sync", headers=auth(admin_token))
            assert failed.status_code == 200
            assert failed.json()["status"] == "degraded"
            assert "feed unavailable" in failed.json()["error"]

            health = client.get("/api/v1/admin/news/health", headers=auth(admin_token)).json()
            assert health["status"] == "degraded"
            assert "feed unavailable" in health["last_error"]
    finally:
        asyncio.run(cleanup(url))
