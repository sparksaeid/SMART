"""Deprecated versions warn; admin force-stop pauses and notifies."""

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
from smart_api.models.notification import Notification
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.models.version_deprecation import VersionDeprecation
from smart_core.config import Settings
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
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


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def seed(url: str) -> tuple[str, str, UUID, UUID, UUID]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            admin = User(
                telegram_id=int(uuid4().int % 1_000_000_000),
                username=f"admin_{uuid4().hex[:6]}",
                language="en",
                role="admin",
            )
            user = User(
                telegram_id=int(uuid4().int % 1_000_000_000),
                username=f"deprecated_{uuid4().hex[:6]}",
                language="en",
            )
            strategy = Strategy(
                key=f"deprecate_{uuid4().hex[:8]}", name="Deprecate", description="Deprecate."
            )
            session.add_all([admin, user, strategy])
            await session.flush()
            version = StrategyVersion(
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
            session.add(version)
            await session.flush()
            candidate = StrategyVersion(
                strategy_id=strategy.id,
                version="1.1.0",
                status="published",
                published_at=NOW,
                changelog_en="Next.",
                changelog_fa="بعدی.",
                params_schema={"type": "object", "properties": {}},
                defaults={},
                min_engine_version="1.0.0",
                content_hash="sha256:" + "b" * 64,
            )
            session.add(candidate)
            await session.flush()
            instance = StrategyInstance(
                user_id=user.id,
                strategy_version_id=version.id,
                name="Deprecated EURUSD",
                params={},
                symbols=["EURUSD"],
                timeframe="M15",
                status="active",
                paper_status="running",
            )
            session.add(instance)
            await session.commit()
            return str(admin.id), str(user.id), version.id, candidate.id, instance.id
    finally:
        await engine.dispose()


def test_deprecated_warning_and_admin_force_stop() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    admin_id, user_id, version_id, candidate_id, instance_id = asyncio.run(seed(url))
    admin_token = create_access_token(admin_id, JWT_SECRET)
    user_token = create_access_token(user_id, JWT_SECRET)

    try:
        with TestClient(create_app(settings(url))) as client:
            forbidden = client.post(
                f"/api/v1/admin/strategies/{version_id}/deprecate",
                json={"message_en": "Old.", "message_fa": "قدیمی."},
                headers=auth(user_token),
            )
            assert forbidden.status_code == 403

            deprecated = client.post(
                f"/api/v1/admin/strategies/{version_id}/deprecate",
                json={"message_en": "Old version.", "message_fa": "نسخه قدیمی."},
                headers=auth(admin_token),
            )
            assert deprecated.status_code == 200

            detail = client.get(f"/api/v1/instances/{instance_id}", headers=auth(user_token))
            warning = detail.json()["version_warning"]
            assert warning["message_en"] == "Old version."
            assert warning["force_stopped_at"] is None

            stopped = client.post(
                f"/api/v1/admin/strategies/{version_id}/force-stop",
                headers=auth(admin_token),
            )
            assert stopped.status_code == 200
            assert stopped.json()["stopped"] == 1

            after = client.get(f"/api/v1/instances/{instance_id}", headers=auth(user_token))
            assert after.json()["paper_status"] == "paused"
            assert after.json()["version_warning"]["force_stopped_at"] is not None

            resume = client.post(f"/api/v1/instances/{instance_id}/start", headers=auth(user_token))
            assert resume.status_code == 409
            assert "force-stopped" in resume.json()["error"]["message"]

            client.post(
                f"/api/v1/admin/strategies/{candidate_id}/deprecate",
                json={"message_en": "Next old.", "message_fa": "بعدی قدیمی."},
                headers=auth(admin_token),
            )
            client.post(
                f"/api/v1/admin/strategies/{candidate_id}/force-stop",
                headers=auth(admin_token),
            )
            upgrade = client.post(
                f"/api/v1/instances/{instance_id}/upgrade",
                json={"version_id": str(candidate_id)},
                headers=auth(user_token),
            )
            assert upgrade.status_code == 409
            assert "force-stopped" in upgrade.json()["error"]["message"]
    finally:
        pass

    async def inspect() -> None:
        engine = create_async_engine(url, poolclass=NullPool)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with factory() as session:
                instance = await session.get(StrategyInstance, instance_id)
                assert instance is not None
                assert instance.risk_pause_reason == "version_force_stopped"
                notification = await session.scalar(
                    select(Notification).where(
                        Notification.user_id == UUID(user_id),
                        Notification.type == "version_force_stopped",
                    )
                )
                assert notification is not None
                audit = await session.scalar(
                    select(AuditLog).where(
                        AuditLog.actor_id == UUID(admin_id),
                        AuditLog.action == "version.force_stopped",
                    )
                )
                assert audit is not None
                deprecation = await session.scalar(
                    select(VersionDeprecation).where(VersionDeprecation.version_id == version_id)
                )
                assert deprecation is not None
                assert deprecation.force_stopped_at is not None
        finally:
            await engine.dispose()

    asyncio.run(inspect())
