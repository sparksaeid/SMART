"""Admin log/audit search never exposes secrets."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.audit import write_audit
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.user import User
from smart_core.config import Settings
from smart_core.logging import configure_logging, get_logger
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
ADMIN_ID = 9301
USER_ID = 9302


class IntegrationSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def settings(url: str, log_dir: Path) -> IntegrationSettings:
    return IntegrationSettings.model_validate(
        {
            "app_env": "dev",
            "database_url": url,
            "jwt_secret": JWT_SECRET,
            "telegram_bot_token": BOT_TOKEN,
            "log_dir": str(log_dir),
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


async def seed(url: str) -> tuple[str, str, str]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            admin = User(
                telegram_id=ADMIN_ID,
                username="logs_admin",
                language="en",
                role="admin",
            )
            user = User(telegram_id=USER_ID, username="logs_user", language="en")
            session.add_all([admin, user])
            await session.commit()
            return (
                str(admin.id),
                create_access_token(str(admin.id), JWT_SECRET),
                create_access_token(str(user.id), JWT_SECRET),
            )
    finally:
        await engine.dispose()


async def seed_audit(url: str, admin_id: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            await write_audit(
                session,
                actor_id=UUID(admin_id),
                action="test.secret_action",
                entity="user",
                entity_id=str(uuid4()),
                diff={"password": "hunter2", "note": "visible"},
            )
            await session.commit()
    finally:
        await engine.dispose()


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_log_and_audit_search_are_filterable_and_scrubbed(tmp_path: Path) -> None:
    url = database_url()
    upgrade(url)
    asyncio.run(cleanup(url))
    admin_id, admin_token, user_token = asyncio.run(seed(url))
    log_dir = tmp_path / "logs"
    configure_logging("INFO", json_logs=True, log_dir=log_dir)
    logger = get_logger("test")
    logger.info(
        "login_attempt",
        request_id="req-1",
        user_id="user-log-1",
        password="hunter2",
        token="secret-token",
    )
    logger.info("background_tick", request_id="req-2", needle="search-me")

    try:
        with TestClient(create_app(settings(url, log_dir))) as client:
            assert client.get("/api/v1/admin/logs", headers=auth(user_token)).status_code == 403

            search = client.get(
                "/api/v1/admin/logs",
                params={"request_id": "req-1", "user_id": "user-log-1"},
                headers=auth(admin_token),
            )
            assert search.status_code == 200
            body = search.json()
            assert body["total"] == 1
            assert body["items"][0]["event"] == "login_attempt"
            rendered = json.dumps(body).lower()
            assert "hunter2" not in rendered
            assert "secret-token" not in rendered

            filtered = client.get(
                "/api/v1/admin/logs",
                params={"q": "search-me"},
                headers=auth(admin_token),
            ).json()
            assert filtered["total"] == 1
            assert filtered["items"][0]["event"] == "background_tick"

            asyncio.run(seed_audit(url, admin_id))
            empty = client.get(
                "/api/v1/admin/audit",
                params={"request_id": "nope"},
                headers=auth(admin_token),
            ).json()
            assert empty["items"] == []

            rows = client.get(
                "/api/v1/admin/audit",
                params={"action": "test.secret_action"},
                headers=auth(admin_token),
            ).json()
            assert rows["total"] == 1
            assert rows["items"][0]["diff"]["note"] == "visible"
            assert "hunter2" not in json.dumps(rows)
    finally:
        asyncio.run(cleanup(url))
