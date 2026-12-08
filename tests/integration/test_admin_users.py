"""Admin user search, redaction, suspension and limit overrides."""

from __future__ import annotations

import asyncio
import json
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
from smart_api.models.account import AccountCredential, BrokerAccount
from smart_api.models.audit import AuditLog
from smart_api.models.backtest import BacktestRun
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.services.backtest_limits import check_limits
from smart_core.config import Settings
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
ADMIN_ID = 8801
TARGET_ID = 8802
OTHER_ID = 8803
NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
JAN = datetime(2026, 1, 1, tzinfo=UTC)
FEB = datetime(2026, 2, 1, tzinfo=UTC)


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
                delete(User).where(User.telegram_id.in_((ADMIN_ID, TARGET_ID, OTHER_ID)))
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
                username="users_admin",
                language="en",
                role="admin",
            )
            target = User(
                telegram_id=TARGET_ID,
                username="support_target",
                language="fa",
                timezone="Asia/Tehran",
            )
            other = User(telegram_id=OTHER_ID, username="someone_else", language="en")
            strategy = Strategy(
                key=f"users_{uuid4().hex[:8]}",
                name="Users",
                description="Users.",
            )
            session.add_all([admin, target, other, strategy])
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
            instance = StrategyInstance(
                user_id=target.id,
                strategy_version_id=version.id,
                name="Support EURUSD",
                params={},
                symbols=["EURUSD"],
                timeframe="M15",
                status="active",
                paper_status="paused",
            )
            session.add(instance)
            await session.flush()
            session.add(
                BacktestRun(
                    user_id=target.id,
                    strategy_instance_id=instance.id,
                    status="done",
                    summary={"net_profit": "10"},
                )
            )
            account = BrokerAccount(
                user_id=target.id,
                server="Aron-Demo",
                login_masked="****9999",
                status="connected",
            )
            session.add(account)
            await session.flush()
            session.add(
                AccountCredential(
                    account_id=account.id,
                    kind="password",
                    envelope={"v": 1, "data": "ciphertext-secret"},
                )
            )
            await session.commit()
            return (
                target.id,
                create_access_token(str(admin.id), JWT_SECRET),
                create_access_token(str(target.id), JWT_SECRET),
                create_access_token(str(other.id), JWT_SECRET),
            )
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
                        select(AuditLog)
                        .where(
                            AuditLog.action == action,
                            AuditLog.entity_id == entity_id,
                        )
                        .order_by(AuditLog.created_at)
                    )
                ).all()
            )
    finally:
        await engine.dispose()


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_admin_user_search_detail_and_suspension() -> None:
    url = database_url()
    upgrade(url)
    asyncio.run(cleanup(url))
    target_id, admin_token, target_token, other_token = asyncio.run(seed(url))

    try:
        with TestClient(create_app(settings(url))) as client:
            denied = client.get("/api/v1/admin/users", headers=auth(target_token))
            assert denied.status_code == 403

            listing = client.get(
                "/api/v1/admin/users",
                params={"q": "support_target"},
                headers=auth(admin_token),
            )
            assert listing.status_code == 200
            body = listing.json()
            assert body["total"] == 1
            assert body["items"][0]["id"] == str(target_id)
            assert "password" not in json.dumps(body).lower()

            detail = client.get(
                f"/api/v1/admin/users/{target_id}",
                headers=auth(admin_token),
            )
            assert detail.status_code == 200
            payload = detail.json()
            assert payload["limits"]["max_concurrent"] == 2
            assert payload["limits"]["daily_quota"] == 30
            assert payload["limits"]["is_override"] is False
            assert payload["backtest_count"] == 1
            assert payload["instances"][0]["strategy_key"]
            rendered = json.dumps(payload).lower()
            for secret in ("ciphertext", "envelope", "password", "login_masked"):
                assert secret not in rendered

            suspended = client.post(
                f"/api/v1/admin/users/{target_id}/suspend",
                json={"reason": "abuse"},
                headers=auth(admin_token),
            )
            assert suspended.status_code == 200
            assert suspended.json() == {
                "user_id": str(target_id),
                "status": "suspended",
                "changed": True,
            }
            blocked = client.get("/api/v1/me", headers=auth(target_token))
            assert blocked.status_code == 403

            admin_id = client.get("/api/v1/me", headers=auth(admin_token)).json()["id"]
            cannot_suspend_admin = client.post(
                f"/api/v1/admin/users/{admin_id}/suspend",
                json={},
                headers=auth(admin_token),
            )
            assert cannot_suspend_admin.status_code == 409

            unsuspended = client.post(
                f"/api/v1/admin/users/{target_id}/unsuspend",
                headers=auth(admin_token),
            )
            assert unsuspended.status_code == 200
            assert unsuspended.json()["status"] == "active"
            assert client.get("/api/v1/me", headers=auth(target_token)).status_code == 200

            updated = client.put(
                f"/api/v1/admin/users/{target_id}/limits",
                json={"max_concurrent": 1, "daily_quota": 0},
                headers=auth(admin_token),
            )
            assert updated.status_code == 200
            limits = updated.json()["limits"]
            assert limits == {
                "max_concurrent": 1,
                "max_years": 5,
                "daily_quota": 0,
                "overflow": "reject",
                "is_override": True,
            }

        suspends = asyncio.run(audit_rows(url, "admin.user_suspended", str(target_id)))
        assert len(suspends) == 1
        assert suspends[0].diff["status"] == {"from": "active", "to": "suspended"}
        assert suspends[0].diff["reason"] == "abuse"
        changes = asyncio.run(audit_rows(url, "admin.user_limits_updated", str(target_id)))
        assert len(changes) == 1
        assert changes[0].diff["to"]["daily_quota"] == 0

        async def rejected() -> str:
            engine = create_async_engine(url, poolclass=NullPool)
            factory = async_sessionmaker(engine, expire_on_commit=False)
            try:
                async with factory() as session:
                    user = await session.get(User, target_id)
                    assert user is not None
                    decision = await check_limits(
                        session,
                        user,
                        settings(url),
                        start=JAN,
                        end=FEB,
                        now=NOW,
                    )
                    assert decision.reason == "daily_quota"
                    return str(decision.reason)
            finally:
                await engine.dispose()

        assert asyncio.run(rejected()) == "daily_quota"
        assert client.get("/api/v1/me", headers=auth(other_token)).status_code == 200
    finally:
        asyncio.run(cleanup(url))
