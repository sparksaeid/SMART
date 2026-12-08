"""Admin strategy catalog, publish checks, changelog and adoption."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.audit import AuditLog
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.services.strategy_verify import StrategyVerificationError
from smart_core.config import Settings
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
ADMIN_ID = 8901
USER_ID = 8902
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
            await session.commit()
    finally:
        await engine.dispose()


async def seed(url: str) -> tuple[str, UUID, str, str]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            admin = User(
                telegram_id=ADMIN_ID,
                username="strategies_admin",
                language="en",
                role="admin",
            )
            user = User(telegram_id=USER_ID, username="strategies_user", language="en")
            strategy = Strategy(
                key=f"admin_{uuid4().hex[:8]}",
                name="Admin strategy",
                description="Admin.",
            )
            session.add_all([admin, user, strategy])
            await session.flush()
            published = StrategyVersion(
                strategy_id=strategy.id,
                version="1.0.0",
                status="published",
                published_at=NOW,
                changelog_en="Initial.",
                changelog_fa="اولیه.",
                params_schema={"type": "object", "properties": {}},
                defaults={},
                min_engine_version="1.0.0",
                content_hash="sha256:" + "a" * 64,
            )
            draft = StrategyVersion(
                strategy_id=strategy.id,
                version="1.1.0",
                changelog_en="Draft.",
                changelog_fa="پیش‌نویس.",
                params_schema={"type": "object", "properties": {}},
                defaults={},
                min_engine_version="1.0.0",
                content_hash="sha256:" + "b" * 64,
            )
            session.add_all([published, draft])
            await session.flush()
            session.add_all(
                [
                    StrategyInstance(
                        user_id=user.id,
                        strategy_version_id=published.id,
                        name="One",
                        params={},
                        symbols=["EURUSD"],
                        timeframe="M15",
                        status="active",
                        paper_status="running",
                    ),
                    StrategyInstance(
                        user_id=user.id,
                        strategy_version_id=published.id,
                        name="Two",
                        params={},
                        symbols=["EURUSD"],
                        timeframe="M15",
                        status="active",
                        paper_status="paused",
                    ),
                ]
            )
            await session.commit()
            return (
                strategy.key,
                draft.id,
                create_access_token(str(admin.id), JWT_SECRET),
                create_access_token(str(user.id), JWT_SECRET),
            )
    finally:
        await engine.dispose()


async def version_status(url: str, version_id: UUID) -> str:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            version = await session.get(StrategyVersion, version_id)
            assert version is not None
            return version.status
    finally:
        await engine.dispose()


async def audit_rows(url: str, action: str, entity_id: str) -> list[AuditLog]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            return list(
                (
                    await session.scalars(
                        select(AuditLog).where(
                            AuditLog.action == action,
                            AuditLog.entity_id == entity_id,
                        )
                    )
                ).all()
            )
    finally:
        await engine.dispose()


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_admin_strategy_list_publish_and_changelog() -> None:
    url = database_url()
    upgrade(url)
    asyncio.run(cleanup(url))
    key, draft_id, admin_token, user_token = asyncio.run(seed(url))
    calls: list[tuple[str, str, str]] = []

    def verifier(key: str, version: str, expected: str) -> None:
        calls.append((key, version, expected))

    def failing(key: str, version: str, expected: str) -> None:
        raise StrategyVerificationError("strategy checks failed")

    try:
        with TestClient(create_app(settings(url), strategy_verifier=failing)) as client:
            assert (
                client.get("/api/v1/admin/strategies", headers=auth(user_token)).status_code == 403
            )
            listing = client.get("/api/v1/admin/strategies", headers=auth(admin_token))
            assert listing.status_code == 200
            strategy = next(item for item in listing.json()["items"] if item["key"] == key)
            versions = strategy["versions"]
            assert [item["version"] for item in versions] == ["1.1.0", "1.0.0"]
            assert versions[1]["adoption"] == 2
            assert versions[0]["status"] == "draft"

            failed = client.post(
                f"/api/v1/admin/strategies/{draft_id}/publish",
                headers=auth(admin_token),
            )
            assert failed.status_code == 422
            assert failed.json()["error"]["details"]["reason"]

        assert asyncio.run(version_status(url, draft_id)) == "draft"

        with TestClient(create_app(settings(url), strategy_verifier=verifier)) as client:
            published = client.post(
                f"/api/v1/admin/strategies/{draft_id}/publish",
                headers=auth(admin_token),
            )
            assert published.status_code == 200
            assert published.json()["status"] == "published"
            assert published.json()["changed"] is True

            repeated = client.post(
                f"/api/v1/admin/strategies/{draft_id}/publish",
                headers=auth(admin_token),
            )
            assert repeated.json()["changed"] is False
            assert len(calls) == 1

            immutable = client.put(
                f"/api/v1/admin/strategies/{draft_id}/changelog",
                json={"changelog_en": "Changed.", "changelog_fa": "تغییر."},
                headers=auth(admin_token),
            )
            assert immutable.status_code == 409

        rows = asyncio.run(audit_rows(url, "strategy.publish", str(draft_id)))
        assert len(rows) == 1
        assert rows[0].diff["version"] == "1.1.0"
    finally:
        asyncio.run(cleanup(url))


def test_changelog_edit_draft_and_force_stop() -> None:
    url = database_url()
    upgrade(url)
    asyncio.run(cleanup(url))
    key, draft_id, admin_token, _user_token = asyncio.run(seed(url))

    with TestClient(create_app(settings(url), strategy_verifier=lambda *args: None)) as client:
        updated = client.put(
            f"/api/v1/admin/strategies/{draft_id}/changelog",
            json={"changelog_en": "Better EMA.", "changelog_fa": "EMA بهتر."},
            headers=auth(admin_token),
        )
        assert updated.status_code == 200
        assert updated.json()["changelog_fa"] == "EMA بهتر."

        listing = next(
            item
            for item in client.get("/api/v1/admin/strategies", headers=auth(admin_token)).json()[
                "items"
            ]
            if item["key"] == key
        )
        published = next(item for item in listing["versions"] if item["version"] == "1.0.0")
        deprecated = client.post(
            f"/api/v1/admin/strategies/{published['id']}/deprecate",
            json={"message_en": "Old.", "message_fa": "قدیمی."},
            headers=auth(admin_token),
        )
        assert deprecated.status_code == 200

        stopped = client.post(
            f"/api/v1/admin/strategies/{published['id']}/force-stop",
            headers=auth(admin_token),
        )
        assert stopped.status_code == 200
        assert stopped.json()["stopped"] == 2

        after = next(
            item
            for item in client.get("/api/v1/admin/strategies", headers=auth(admin_token)).json()[
                "items"
            ]
            if item["key"] == key
        )
        target = next(item for item in after["versions"] if item["version"] == "1.0.0")
        assert target["deprecated_at"] is not None
        assert target["force_stopped_at"] is not None

    changes = asyncio.run(audit_rows(url, "strategy.changelog_updated", str(draft_id)))
    assert len(changes) == 1
    assert changes[0].diff["to"]["changelog_en"] == "Better EMA."
