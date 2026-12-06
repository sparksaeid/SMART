"""Coverage endpoint: sufficient range, available range and auth errors."""

from __future__ import annotations

import asyncio
import json
import os
from datetime import UTC, datetime, timedelta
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
from smart_marketdata.types import Timeframe
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
TELEGRAM_ID = 7301
JAN = datetime(2026, 1, 1, tzinfo=UTC)
FEB = datetime(2026, 2, 1, tzinfo=UTC)
SYNC = datetime(2026, 2, 1, 1, 0, tzinfo=UTC)


class IntegrationSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def settings(database_url: str, data_dir: Path) -> IntegrationSettings:
    return IntegrationSettings.model_validate(
        {
            "app_env": "dev",
            "database_url": database_url,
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


async def create_user(url: str) -> str:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = User(telegram_id=TELEGRAM_ID, username="coverage", language="en")
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return str(user.id)
    finally:
        await engine.dispose()


async def delete_user(url: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM users WHERE telegram_id = :telegram_id"),
                {"telegram_id": TELEGRAM_ID},
            )
    finally:
        await engine.dispose()


def seed_manifest(root: Path) -> str:
    coverage = Coverage(
        symbol="EURUSD",
        timeframe=Timeframe.M15,
        ranges=(CoverageRange(JAN, FEB),),
        rows=100,
        last_sync=SYNC,
        quality_flags=("gap",),
    )
    manifest = Manifest(broker="paper", entries={"EURUSD:M15": coverage})
    path = root / "manifests" / "paper" / "EURUSD-M15.json"
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps({**manifest.as_dict(), "data_version": manifest.data_version}),
        encoding="utf-8",
    )
    return manifest.data_version


def prepare(url: str, tmp_path: Path) -> tuple[IntegrationSettings, str, str]:
    upgrade(url)
    asyncio.run(delete_user(url))
    version = seed_manifest(tmp_path)
    user_id = asyncio.run(create_user(url))
    return settings(url, tmp_path), create_access_token(user_id, JWT_SECRET), version


def test_sufficient_and_insufficient_coverage(tmp_path: Path) -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    app_settings, token, data_version = prepare(url, tmp_path)
    try:
        with TestClient(create_app(app_settings)) as client:
            covered = client.get(
                "/api/v1/data/coverage",
                params={
                    "symbol": "eurusd",
                    "timeframe": "M15",
                    "start": JAN.isoformat(),
                    "end": FEB.isoformat(),
                },
                headers=auth(token),
            )
            assert covered.status_code == 200
            body = covered.json()
            assert body["covered"] is True
            assert body["data_version"] == data_version
            assert body["available_start"] == JAN.isoformat().replace("+00:00", "Z")
            assert body["available_end"] == FEB.isoformat().replace("+00:00", "Z")
            assert body["quality_flags"] == ["gap"]

            insufficient = client.get(
                "/api/v1/data/coverage",
                params={
                    "symbol": "EURUSD",
                    "timeframe": "M15",
                    "start": JAN.isoformat(),
                    "end": (FEB + timedelta(days=1)).isoformat(),
                },
                headers=auth(token),
            )
            assert insufficient.status_code == 200
            body = insufficient.json()
            assert body["covered"] is False
            assert body["data_version"] is None
            assert body["available_end"] == FEB.isoformat().replace("+00:00", "Z")
    finally:
        asyncio.run(delete_user(url))


def test_unknown_symbol_auth_and_invalid_ranges(tmp_path: Path) -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    app_settings, token, _ = prepare(url, tmp_path)
    try:
        with TestClient(create_app(app_settings)) as client:
            assert (
                client.get(
                    "/api/v1/data/coverage",
                    params={
                        "symbol": "EURUSD",
                        "timeframe": "M15",
                        "start": JAN.isoformat(),
                        "end": FEB.isoformat(),
                    },
                ).status_code
                == 401
            )
            unknown = client.get(
                "/api/v1/data/coverage",
                params={
                    "symbol": "AUDCAD",
                    "timeframe": "M15",
                    "start": JAN.isoformat(),
                    "end": FEB.isoformat(),
                },
                headers=auth(token),
            )
            assert unknown.status_code == 200
            assert unknown.json()["covered"] is False
            assert unknown.json()["available_start"] is None

            invalid = client.get(
                "/api/v1/data/coverage",
                params={
                    "symbol": "EURUSD",
                    "timeframe": "M15",
                    "start": FEB.isoformat(),
                    "end": JAN.isoformat(),
                },
                headers=auth(token),
            )
            assert invalid.status_code == 422
    finally:
        asyncio.run(delete_user(url))
