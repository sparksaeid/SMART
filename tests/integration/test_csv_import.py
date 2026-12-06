"""Admin CSV import, provenance and sync/quality health surface."""

from __future__ import annotations

import asyncio
import json
import os
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.user import User
from smart_core.config import Settings
from smart_marketdata.coverage import Coverage, CoverageRange, Manifest
from smart_marketdata.store import ParquetCandleStore
from smart_marketdata.types import Timeframe
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
ADMIN_ID = 7401
USER_ID = 7402
JAN = datetime(2026, 1, 1, tzinfo=UTC)
FEB = datetime(2026, 2, 1, tzinfo=UTC)
SYNC = datetime(2026, 2, 1, 1, 0, tzinfo=UTC)
CSV = """open_time,open,high,low,close,tick_volume,spread
2026-01-01T10:00:00+00:00,1.10000,1.10020,1.09980,1.10005,10,0.00010
2026-01-01T10:15:00+00:00,1.10005,1.10025,1.09985,1.10010,11,0.00010
2026-01-01T10:30:00+00:00,1.10010,1.10030,1.09990,1.10015,12,0.00010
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
            "data_dir": data_dir,
        }
    )


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def upgrade(url: str) -> None:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")


async def create_user(url: str, telegram_id: int, role: str) -> str:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = User(telegram_id=telegram_id, username=f"data_{telegram_id}", role=role)
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return str(user.id)
    finally:
        await engine.dispose()


async def delete_users(url: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM users WHERE telegram_id IN (:admin, :user)"),
                {"admin": ADMIN_ID, "user": USER_ID},
            )
    finally:
        await engine.dispose()


def prepare(url: str, tmp_path: Path) -> tuple[IntegrationSettings, str, str]:
    upgrade(url)
    asyncio.run(delete_users(url))
    admin = asyncio.run(create_user(url, ADMIN_ID, "admin"))
    user = asyncio.run(create_user(url, USER_ID, "user"))
    return (
        settings(url, tmp_path),
        create_access_token(admin, JWT_SECRET),
        create_access_token(user, JWT_SECRET),
    )


def test_csv_import_writes_candles_and_provenance(tmp_path: Path) -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    app_settings, admin_token, user_token = prepare(url, tmp_path)
    try:
        with TestClient(create_app(app_settings)) as client:
            forbidden = client.post(
                "/api/v1/admin/data/import",
                json={"symbol": "EURUSD", "timeframe": "M15", "csv": CSV},
                headers=auth(user_token),
            )
            assert forbidden.status_code == 403

            imported = client.post(
                "/api/v1/admin/data/import",
                json={"symbol": "EURUSD", "timeframe": "M15", "csv": CSV},
                headers=auth(admin_token),
            )
            assert imported.status_code == 200
            body = imported.json()
            assert body["rows"] == 3
            assert body["provenance"] == "imports/paper/EURUSD-M15.json"

            store = ParquetCandleStore(tmp_path / "candles", broker="paper")
            candles = list(store.read("EURUSD", Timeframe.M15, JAN, FEB))
            assert len(candles) == 3
            assert candles[0].open == Decimal("1.10000")

            provenance = json.loads(
                (tmp_path / "imports" / "paper" / "EURUSD-M15.json").read_text(encoding="utf-8")
            )
            assert provenance["source"] == "csv"
            assert provenance["rows"] == 3
    finally:
        asyncio.run(delete_users(url))


def test_invalid_csv_is_rejected(tmp_path: Path) -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    app_settings, admin_token, _ = prepare(url, tmp_path)
    try:
        with TestClient(create_app(app_settings)) as client:
            response = client.post(
                "/api/v1/admin/data/import",
                json={
                    "symbol": "EURUSD",
                    "timeframe": "M15",
                    "csv": "open_time,open,close\n2026-01-01T10:00:00+00:00,1.1,1.1\n",
                },
                headers=auth(admin_token),
            )
            assert response.status_code == 422
    finally:
        asyncio.run(delete_users(url))


def test_health_surface_merges_sync_and_coverage(tmp_path: Path) -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    app_settings, admin_token, _ = prepare(url, tmp_path)
    coverage = Coverage(
        symbol="EURUSD",
        timeframe=Timeframe.M15,
        ranges=(CoverageRange(JAN, FEB),),
        rows=3,
        last_sync=SYNC,
    )
    manifest = Manifest(broker="paper", entries={"EURUSD:M15": coverage})
    manifest_path = tmp_path / "manifests" / "paper" / "EURUSD-M15.json"
    manifest_path.parent.mkdir(parents=True)
    manifest_path.write_text(
        json.dumps({**manifest.as_dict(), "data_version": manifest.data_version}),
        encoding="utf-8",
    )
    health_path = tmp_path / "health" / "paper" / "EURUSD-M15.json"
    health_path.parent.mkdir(parents=True)
    health_path.write_text(
        json.dumps(
            {
                "broker": "paper",
                "symbol": "EURUSD",
                "timeframe": "M15",
                "status": "failed",
                "rows": 3,
                "quality_flags": ["gap"],
                "attempts": 1,
                "data_version": manifest.data_version,
                "error": "provider timeout",
                "last_sync": SYNC.isoformat(),
            }
        ),
        encoding="utf-8",
    )
    try:
        with TestClient(create_app(app_settings)) as client:
            response = client.get("/api/v1/admin/data/health", headers=auth(admin_token))
            assert response.status_code == 200
            item = response.json()["items"][0]
            assert item["status"] == "failed"
            assert item["error"] == "provider timeout"
            assert item["quality_flags"] == ["gap"]
            assert item["coverage_start"] == JAN.isoformat().replace("+00:00", "Z")
            assert item["coverage_end"] == FEB.isoformat().replace("+00:00", "Z")
    finally:
        asyncio.run(delete_users(url))
