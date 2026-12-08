"""Admin instance operations, global stop and maintenance mode."""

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
from smart_core.config import Settings
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
ADMIN_ID = 9001
USER_ONE_ID = 9002
USER_TWO_ID = 9003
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


class FakeRedis:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self.values.get(key)

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        del ex
        self.values[key] = value

    async def delete(self, key: str) -> None:
        self.values.pop(key, None)

    async def aclose(self) -> None:
        return None


async def cleanup(url: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            await session.execute(
                delete(User).where(User.telegram_id.in_((ADMIN_ID, USER_ONE_ID, USER_TWO_ID)))
            )
            await session.commit()
    finally:
        await engine.dispose()


async def seed(url: str) -> tuple[UUID, str, str, str]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            admin = User(
                telegram_id=ADMIN_ID,
                username="instances_admin",
                language="en",
                role="admin",
            )
            one = User(
                telegram_id=USER_ONE_ID,
                username="live_one",
                language="en",
                timezone="UTC",
            )
            two = User(
                telegram_id=USER_TWO_ID,
                username="live_two",
                language="fa",
                timezone="Asia/Tehran",
            )
            strategy = Strategy(
                key=f"instances_{uuid4().hex[:8]}",
                name="Instances",
                description="Instances.",
            )
            session.add_all([admin, one, two, strategy])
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
            live_one = StrategyInstance(
                user_id=one.id,
                strategy_version_id=version.id,
                name="Live one",
                params={},
                symbols=["EURUSD"],
                timeframe="M15",
                status="active",
                mode="live",
            )
            live_two = StrategyInstance(
                user_id=two.id,
                strategy_version_id=version.id,
                name="Live two",
                params={},
                symbols=["EURUSD"],
                timeframe="M15",
                status="active",
                mode="live",
            )
            paper = StrategyInstance(
                user_id=one.id,
                strategy_version_id=version.id,
                name="Paper one",
                params={},
                symbols=["EURUSD"],
                timeframe="M15",
                status="active",
                mode="paper",
                paper_status="running",
            )
            session.add_all([live_one, live_two, paper])
            await session.commit()
            return (
                live_one.id,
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


async def notification_types(url: str) -> list[str]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            return list((await session.scalars(select(Notification.type))).all())
    finally:
        await engine.dispose()


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_instance_operations_and_global_stop() -> None:
    url = database_url()
    upgrade(url)
    asyncio.run(cleanup(url))
    live_one_id, admin_token, one_token, _two_token = asyncio.run(seed(url))

    try:
        app = create_app(settings(url))
        with TestClient(app) as client:
            app.state.redis = FakeRedis()
            app.state.maintenance_available = True
            assert client.get("/api/v1/admin/instances", headers=auth(one_token)).status_code == 403
            listing = client.get(
                "/api/v1/admin/instances",
                params={"mode": "live"},
                headers=auth(admin_token),
            )
            assert listing.status_code == 200
            assert listing.json()["total"] == 2

            filtered = client.get(
                "/api/v1/admin/instances",
                params={"q": "Live one"},
                headers=auth(admin_token),
            ).json()
            assert filtered["total"] == 1
            assert filtered["items"][0]["mode"] == "live"

            paused = client.post(
                f"/api/v1/admin/instances/{live_one_id}/pause",
                json={"reason": "support"},
                headers=auth(admin_token),
            )
            assert paused.status_code == 200
            assert paused.json()["risk_pause_reason"] == "admin_paused"

            wrong = client.post(
                "/api/v1/admin/instances/emergency-stop",
                json={"confirmation": "stop"},
                headers=auth(admin_token),
            )
            assert wrong.status_code == 422

            stopped = client.post(
                "/api/v1/admin/instances/emergency-stop",
                json={"confirmation": "STOP ALL"},
                headers=auth(admin_token),
            )
            assert stopped.status_code == 200
            assert stopped.json()["stopped"] == 2

            after = client.get(
                "/api/v1/admin/instances",
                params={"mode": "live"},
                headers=auth(admin_token),
            ).json()
            assert {item["risk_pause_reason"] for item in after["items"]} == {
                "global_emergency_stop"
            }

            paper = client.get(
                "/api/v1/admin/instances",
                params={"mode": "paper"},
                headers=auth(admin_token),
            ).json()["items"][0]
            assert paper["paper_status"] == "running"
            paper_stop = client.post(
                f"/api/v1/admin/instances/{paper['id']}/stop",
                json={"reason": "cleanup"},
                headers=auth(admin_token),
            )
            assert paper_stop.status_code == 200
            assert paper_stop.json()["paper_status"] == "stopped"

        paused_rows = asyncio.run(audit_rows(url, "admin.instance_paused"))
        assert any(row.entity_id == str(live_one_id) for row in paused_rows)
        assert asyncio.run(audit_rows(url, "admin.global_emergency_stop"))
        stopped_rows = asyncio.run(audit_rows(url, "admin.instance_stopped"))
        assert any(row.diff.get("reason") == "cleanup" for row in stopped_rows)
        types = asyncio.run(notification_types(url))
        assert "platform_emergency_stop" in types
        assert "instance_stopped" in types
    finally:
        asyncio.run(cleanup(url))


def test_maintenance_mode_blocks_non_admin_traffic() -> None:
    url = database_url()
    upgrade(url)
    asyncio.run(cleanup(url))
    _live, admin_token, one_token, _two = asyncio.run(seed(url))

    try:
        app = create_app(settings(url))
        with TestClient(app) as client:
            app.state.redis = FakeRedis()
            app.state.maintenance_available = True
            enabled = client.put(
                "/api/v1/admin/maintenance",
                json={
                    "enabled": True,
                    "message_en": "Upgrading now.",
                    "message_fa": "در حال به‌روزرسانی.",
                },
                headers=auth(admin_token),
            )
            assert enabled.status_code == 200
            assert enabled.json()["enabled"] is True

            blocked = client.get("/api/v1/me", headers=auth(one_token))
            assert blocked.status_code == 503
            error = blocked.json()["error"]
            assert error["code"] == "maintenance"
            assert error["details"]["message_fa"] == "در حال به‌روزرسانی."
            assert blocked.headers["Retry-After"] == "300"

            still_admin = client.get("/api/v1/admin/instances", headers=auth(admin_token))
            assert still_admin.status_code == 200

            disabled = client.put(
                "/api/v1/admin/maintenance",
                json={"enabled": False},
                headers=auth(admin_token),
            )
            assert disabled.status_code == 200
            assert client.get("/api/v1/me", headers=auth(one_token)).status_code == 200

        assert asyncio.run(audit_rows(url, "admin.maintenance_enabled"))
        assert asyncio.run(audit_rows(url, "admin.maintenance_disabled"))
    finally:
        asyncio.run(cleanup(url))
