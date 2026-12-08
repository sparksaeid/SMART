"""Admin routes reject normal users and audit mutations/denials."""

from __future__ import annotations

import asyncio
import os
import re
from datetime import UTC, datetime
from typing import Any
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
from smart_api.models.user import User
from smart_core.config import Settings
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
ADMIN_ID = 8601
USER_ID = 8602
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


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def seed(url: str) -> tuple[str, str, UUID]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            await session.execute(delete(User).where(User.telegram_id.in_((ADMIN_ID, USER_ID))))
            admin = User(
                telegram_id=ADMIN_ID,
                username="admin_access",
                language="en",
                role="admin",
            )
            user = User(
                telegram_id=USER_ID,
                username="admin_denied",
                language="en",
            )
            strategy = Strategy(
                key=f"admin_access_{uuid4().hex[:8]}",
                name="Admin",
                description="Admin access.",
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
            await session.commit()
            return str(admin.id), str(user.id), version.id
    finally:
        await engine.dispose()


async def audit_rows(url: str, action: str) -> list[AuditLog]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            return list(
                (
                    await session.scalars(
                        select(AuditLog)
                        .where(AuditLog.action == action)
                        .order_by(AuditLog.created_at)
                    )
                ).all()
            )
    finally:
        await engine.dispose()


def test_every_admin_route_rejects_normal_users() -> None:
    url = database_url()
    upgrade(url)
    _admin, user_id, _version = asyncio.run(seed(url))
    token = create_access_token(user_id, JWT_SECRET)
    app = create_app(settings(url))

    calls: list[tuple[str, str]] = []
    with TestClient(app) as client:
        paths = app.openapi()["paths"]
        for path, operations in paths.items():
            if not path.startswith("/api/v1/admin"):
                continue
            for method in sorted(set(operations) & {"get", "post", "put", "patch", "delete"}):
                target = re.sub(r"\{[^}]+\}", str(uuid4()), path)
                if method == "get":
                    response = client.get(target, headers=auth(token))
                else:
                    response = client.request(method.upper(), target, json={}, headers=auth(token))
                calls.append((method.upper(), path))
                assert response.status_code == 403, (method, path, response.text)

    assert calls
    assert any(path.endswith("/import") for _method, path in calls)


def test_admin_mutation_and_denied_attempt_are_audited() -> None:
    url = database_url()
    upgrade(url)
    admin_id, user_id, version_id = asyncio.run(seed(url))
    admin_token = create_access_token(admin_id, JWT_SECRET)
    user_token = create_access_token(user_id, JWT_SECRET)
    payload: dict[str, Any] = {"message_en": "Old.", "message_fa": "قدیمی."}

    with TestClient(create_app(settings(url))) as client:
        denied = client.post(
            f"/api/v1/admin/strategies/{version_id}/deprecate",
            json=payload,
            headers=auth(user_token),
        )
        assert denied.status_code == 403

        denied_read = client.get(
            "/api/v1/admin/data/health",
            headers=auth(user_token),
        )
        assert denied_read.status_code == 403

        allowed = client.post(
            f"/api/v1/admin/strategies/{version_id}/deprecate",
            json=payload,
            headers=auth(admin_token),
        )
        assert allowed.status_code == 200

    rows = asyncio.run(audit_rows(url, "admin.request"))
    user_rows = [row for row in rows if str(row.actor_id) == user_id]
    admin_rows = [row for row in rows if str(row.actor_id) == admin_id]
    assert {row.diff["status"] for row in user_rows} == {403}
    assert {row.diff["method"] for row in user_rows} == {"POST", "GET"}
    assert len(admin_rows) == 1
    assert admin_rows[0].diff["status"] == 200
    assert admin_rows[0].entity == "admin:strategies"
    assert admin_rows[0].request_id
