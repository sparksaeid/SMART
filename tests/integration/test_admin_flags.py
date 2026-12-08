"""Admin platform flags, risk ceilings and quota enforcement."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.audit import AuditLog
from smart_api.models.platform_flags import PlatformFlags
from smart_api.models.user import User
from smart_api.services.backtest_limits import check_limits
from smart_api.services.platform_flags import caps_from_flags
from smart_core.config import Settings
from smart_risk.profile import RiskProfile
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
ADMIN_ID = 9401
USER_ID = 9402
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
            await session.execute(delete(User).where(User.telegram_id.in_((ADMIN_ID, USER_ID))))
            await session.execute(delete(PlatformFlags))
            await session.commit()
    finally:
        await engine.dispose()


async def seed(url: str) -> tuple[str, str, str, str]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            admin = User(
                telegram_id=ADMIN_ID,
                username="flags_admin",
                language="en",
                role="admin",
            )
            user = User(telegram_id=USER_ID, username="flags_user", language="en")
            session.add_all([admin, user])
            await session.commit()
            return (
                str(admin.id),
                str(user.id),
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


def test_flags_update_clamp_risk_and_enforce_quota() -> None:
    url = database_url()
    upgrade(url)
    asyncio.run(cleanup(url))
    admin_id, user_id, admin_token, user_token = asyncio.run(seed(url))

    try:
        with TestClient(create_app(settings(url))) as client:
            assert client.get("/api/v1/admin/flags", headers=auth(user_token)).status_code == 403

            defaults = client.get("/api/v1/admin/flags", headers=auth(admin_token))
            assert defaults.status_code == 200
            body = defaults.json()
            assert body["live_trading_enabled"] is False
            assert Decimal(body["risk_max_risk_percent"]) == Decimal("2")
            assert body["backtest_daily_quota"] == 30

            updated = client.put(
                "/api/v1/admin/flags",
                json={
                    "live_trading_enabled": True,
                    "risk_max_risk_percent": "1",
                    "backtest_daily_quota": 0,
                },
                headers=auth(admin_token),
            )
            assert updated.status_code == 200
            assert updated.json()["live_trading_enabled"] is True
            assert Decimal(updated.json()["risk_max_risk_percent"]) == Decimal("1")
            assert updated.json()["backtest_daily_quota"] == 0

        assert asyncio.run(audit_rows(url, "admin.flags_updated"))

        async def verify() -> None:
            engine = create_async_engine(url, poolclass=NullPool)
            factory = async_sessionmaker(engine, expire_on_commit=False)
            try:
                async with factory() as session:
                    flags = await session.get(PlatformFlags, 1)
                    assert flags is not None
                    caps = caps_from_flags(flags)
                    profile = RiskProfile(
                        max_risk_per_trade_pct=Decimal("5"),
                        max_total_open_risk_pct=Decimal("20"),
                    )
                    clamped = profile.clamped(caps)
                    assert clamped.profile.max_risk_per_trade_pct == Decimal("1")
                    assert clamped.profile.max_total_open_risk_pct == Decimal("10")

                    user = await session.get(User, user_id)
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
            finally:
                await engine.dispose()

        asyncio.run(verify())
        assert admin_id
    finally:
        asyncio.run(cleanup(url))
