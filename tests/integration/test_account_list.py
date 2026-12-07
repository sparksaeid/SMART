"""Account list/detail: tenant scoping, snapshots and failure states."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.user import User
from smart_brokers.errors import AuthError
from smart_brokers.types import BrokerAccountInfo
from smart_core.config import Settings
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
USER_A = 8501
USER_B = 8502
LOGIN = 12345678


class IntegrationSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def settings(database_url: str) -> IntegrationSettings:
    return IntegrationSettings.model_validate(
        {
            "app_env": "dev",
            "database_url": database_url,
            "jwt_secret": JWT_SECRET,
            "telegram_bot_token": BOT_TOKEN,
            "credential_master_key": "test-master-key",
        }
    )


class FakeValidator:
    def __init__(self) -> None:
        self.error: Exception | None = None

    async def validate(self, *, login: int, password: str, server: str) -> BrokerAccountInfo:
        if self.error is not None:
            raise self.error
        return BrokerAccountInfo(
            login=login,
            server=server,
            currency="USD",
            balance=Decimal("1000.00"),
            equity=Decimal("1001.50"),
            margin_used=Decimal("100.00"),
            free_margin=Decimal("901.50"),
            leverage=100,
            trade_allowed=False,
            as_of=datetime(2026, 12, 7, 9, 0, tzinfo=UTC),
        )


def upgrade(url: str) -> None:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")


async def delete_users(url: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM users WHERE telegram_id IN (:a, :b)"),
                {"a": USER_A, "b": USER_B},
            )
    finally:
        await engine.dispose()


async def create_user(url: str, telegram_id: int) -> str:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = User(telegram_id=telegram_id, username=f"accounts_{telegram_id}", language="en")
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return str(user.id)
    finally:
        await engine.dispose()


def prepare(url: str) -> tuple[str, str, IntegrationSettings]:
    upgrade(url)
    asyncio.run(delete_users(url))
    user_a = asyncio.run(create_user(url, USER_A))
    user_b = asyncio.run(create_user(url, USER_B))
    return (
        create_access_token(user_a, JWT_SECRET),
        create_access_token(user_b, JWT_SECRET),
        settings(url),
    )


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def payload(**overrides: Any) -> dict[str, Any]:
    return {
        "broker": "aron",
        "server": "AronMarkets-Demo",
        "login": LOGIN,
        "password": "broker-password",
        **overrides,
    }


def test_list_and_detail_are_tenant_scoped_and_include_a_snapshot() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    token_a, token_b, resolved = prepare(url)
    validator = FakeValidator()
    app = create_app(resolved, account_validator=validator)

    try:
        with TestClient(app) as client:
            app.state.redis = None
            created = client.post("/api/v1/accounts", json=payload(), headers=auth(token_a))
            assert created.status_code == 201
            account_id = created.json()["id"]

            listed = client.get("/api/v1/accounts", headers=auth(token_a))
            assert listed.status_code == 200
            items = listed.json()["items"]
            assert [item["id"] for item in items] == [account_id]
            assert items[0]["login_masked"] == "••••5678"
            assert items[0]["status"] == "connected"
            assert items[0]["last_sync_at"] is not None

            detail = client.get(f"/api/v1/accounts/{account_id}", headers=auth(token_a))
            assert detail.status_code == 200
            body = detail.json()
            assert body["snapshot"]["balance"] == "1000.00"
            assert body["snapshot"]["equity"] == "1001.50"
            assert body["snapshot"]["leverage"] == 100
            assert body["snapshot"]["currency"] == "USD"

            foreign = client.get(f"/api/v1/accounts/{account_id}", headers=auth(token_b))
            assert foreign.status_code == 404
            assert client.get("/api/v1/accounts", headers=auth(token_b)).json()["items"] == []
    finally:
        asyncio.run(delete_users(url))


def test_detail_marks_the_account_on_a_broker_failure() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    token, _, resolved = prepare(url)
    validator = FakeValidator()
    app = create_app(resolved, account_validator=validator)

    try:
        with TestClient(app) as client:
            app.state.redis = None
            created = client.post("/api/v1/accounts", json=payload(), headers=auth(token))
            account_id = created.json()["id"]
            validator.error = AuthError("Authorization failed")

            detail = client.get(f"/api/v1/accounts/{account_id}", headers=auth(token))
            assert detail.status_code == 200
            assert detail.json()["status"] == "error"
            assert detail.json()["snapshot"] is None
    finally:
        asyncio.run(delete_users(url))
