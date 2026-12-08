"""Admin market-data coverage, quality, re-sync and CSV audit."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.audit import AuditLog
from smart_api.models.user import User
from smart_core.config import Settings
from smart_marketdata.fixture import FixtureProvider
from smart_marketdata.types import Candle, Timeframe
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
ADMIN_ID = 9101
USER_ID = 9102
JAN = datetime(2026, 1, 1, 10, 0, tzinfo=UTC)
END = datetime(2026, 1, 1, 11, 0, tzinfo=UTC)
CSV = """open_time,open,high,low,close,tick_volume,spread
2026-01-01T10:00:00+00:00,1.10000,1.10200,1.09900,1.10100,100,0.00010
2026-01-01T10:15:00+00:00,1.10100,1.10300,1.10000,1.10200,110,0.00010
"""


class IntegrationSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def settings(url: str, data_dir: Path) -> IntegrationSettings:
    return IntegrationSettings.model_validate(
        {
            "app_env": "dev",
            "database_url": url,
            "jwt_secret": JWT_SECRET,
            "telegram_bot_token": BOT_TOKEN,
            "data_dir": str(data_dir),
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


async def seed(url: str) -> tuple[str, str]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            admin = User(
                telegram_id=ADMIN_ID,
                username=f"data_admin_{uuid4().hex[:6]}",
                language="en",
                role="admin",
            )
            user = User(
                telegram_id=USER_ID,
                username=f"data_user_{uuid4().hex[:6]}",
                language="en",
            )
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


def candles() -> list[Candle]:
    rows = []
    for minute in (0, 15, 30):
        open_time = JAN.replace(minute=minute)
        rows.append(
            Candle(
                symbol="EURUSD",
                timeframe=Timeframe.M15,
                open_time=open_time,
                open=Decimal("1.10000"),
                high=Decimal("1.10200"),
                low=Decimal("1.09900"),
                close=Decimal("1.10100"),
                tick_volume=100,
                spread=Decimal("0.00010"),
            )
        )
    return rows


def test_resync_coverage_quality_and_audit(tmp_path: Path) -> None:
    url = database_url()
    upgrade(url)
    asyncio.run(cleanup(url))
    admin_token, user_token = asyncio.run(seed(url))
    provider = FixtureProvider(candles={("EURUSD", Timeframe.M15): candles()})

    try:
        app = create_app(settings(url, tmp_path), data_provider=provider)
        with TestClient(app) as client:
            assert (
                client.get("/api/v1/admin/data/coverage", headers=auth(user_token)).status_code
                == 403
            )
            first = client.post(
                "/api/v1/admin/data/resync",
                json={
                    "symbol": "EURUSD",
                    "timeframe": "M15",
                    "start": JAN.isoformat(),
                    "end": END.isoformat(),
                },
                headers=auth(admin_token),
            )
            assert first.status_code == 200
            run = first.json()
            assert run["written"] == 3
            assert run["total_rows"] == 3

            coverage = client.get("/api/v1/admin/data/coverage", headers=auth(admin_token)).json()
            assert len(coverage["items"]) == 1
            item = coverage["items"][0]
            assert item["symbol"] == "EURUSD"
            assert datetime.fromisoformat(item["ranges"][0]["start"]) == JAN
            assert item["data_version"] == run["data_version"]

            quality = client.get(
                "/api/v1/admin/data/quality",
                params={
                    "symbol": "EURUSD",
                    "timeframe": "M15",
                    "start": JAN.isoformat(),
                    "end": END.isoformat(),
                },
                headers=auth(admin_token),
            )
            assert quality.status_code == 200
            report = quality.json()
            assert report["rows"] == 3
            assert report["ok"] is True
            assert report["issues"] == []

            second = client.post(
                "/api/v1/admin/data/resync",
                json={
                    "symbol": "EURUSD",
                    "timeframe": "M15",
                    "start": JAN.isoformat(),
                    "end": END.isoformat(),
                },
                headers=auth(admin_token),
            )
            assert second.status_code == 200
            assert second.json()["written"] == 0
            assert second.json()["data_version"] == run["data_version"]

        rows = asyncio.run(audit_rows(url, "admin.data_resync"))
        assert any(row.diff.get("written") == 3 for row in rows)
        assert any(row.diff.get("written") == 0 for row in rows)
    finally:
        asyncio.run(cleanup(url))


def test_csv_import_is_audited_and_provider_gap_is_explicit(tmp_path: Path) -> None:
    url = database_url()
    upgrade(url)
    asyncio.run(cleanup(url))
    admin_token, _user_token = asyncio.run(seed(url))

    try:
        with TestClient(create_app(settings(url, tmp_path))) as client:
            imported = client.post(
                "/api/v1/admin/data/import",
                json={"symbol": "EURUSD", "timeframe": "M15", "csv": CSV},
                headers=auth(admin_token),
            )
            assert imported.status_code == 200
            assert imported.json()["rows"] == 2

            unavailable = client.post(
                "/api/v1/admin/data/resync",
                json={
                    "symbol": "EURUSD",
                    "timeframe": "M15",
                    "start": JAN.isoformat(),
                    "end": END.isoformat(),
                },
                headers=auth(admin_token),
            )
            assert unavailable.status_code == 503
            assert unavailable.json()["error"]["code"] == "broker_unavailable"

        rows = asyncio.run(audit_rows(url, "admin.data_import"))
        assert any(row.diff.get("rows") == 2 for row in rows)
    finally:
        asyncio.run(cleanup(url))
