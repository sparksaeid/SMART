"""Account deletion: tenant isolation, credential wipe, terminal stop and audit."""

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
from smart_api.models.account import AccountCredential, BrokerAccount
from smart_api.models.audit import AuditLog
from smart_api.models.user import User
from smart_brokers.types import BrokerAccountInfo
from smart_core.config import Settings
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
USER_A = 8601
USER_B = 8602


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
    async def validate(self, *, login: int, password: str, server: str) -> BrokerAccountInfo:
        return BrokerAccountInfo(
            login=login,
            server=server,
            currency="USD",
            balance=Decimal("1000.00"),
            equity=Decimal("1000.00"),
            margin_used=Decimal("0"),
            free_margin=Decimal("1000.00"),
            leverage=100,
            trade_allowed=False,
            as_of=datetime(2026, 12, 7, 9, 0, tzinfo=UTC),
        )


class FakeTerminator:
    def __init__(self) -> None:
        self.stopped: list[str] = []

    def stop(self, account_id: str) -> None:
        self.stopped.append(account_id)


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
            user = User(telegram_id=telegram_id, username=f"delete_{telegram_id}", language="en")
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return str(user.id)
    finally:
        await engine.dispose()


async def counts(url: str, account_id: str | None = None) -> tuple[int, int, int]:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            accounts = await connection.scalar(select(func.count()).select_from(BrokerAccount))
            credentials = await connection.scalar(
                select(func.count()).select_from(AccountCredential)
            )
            audit_query = (
                select(func.count())
                .select_from(AuditLog)
                .where(AuditLog.action == "account.deleted")
            )
            if account_id is not None:
                audit_query = audit_query.where(AuditLog.entity_id == account_id)
            audits = await connection.scalar(audit_query)
            return int(accounts or 0), int(credentials or 0), int(audits or 0)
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


def payload() -> dict[str, Any]:
    return {
        "broker": "aron",
        "server": "AronMarkets-Demo",
        "login": 12345678,
        "password": "broker-password",
    }


def test_delete_wipes_rows_stops_the_terminal_and_audits() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    token, _, resolved = prepare(url)
    terminator = FakeTerminator()
    app = create_app(
        resolved,
        account_validator=FakeValidator(),
        account_terminator=terminator,
    )

    try:
        with TestClient(app) as client:
            app.state.redis = None
            created = client.post("/api/v1/accounts", json=payload(), headers=auth(token))
            account_id = created.json()["id"]

            deleted = client.delete(f"/api/v1/accounts/{account_id}", headers=auth(token))
            assert deleted.status_code == 204
            assert terminator.stopped == [account_id]
            assert asyncio.run(counts(url, account_id)) == (0, 0, 1)

            listed = client.get("/api/v1/accounts", headers=auth(token))
            assert listed.json()["items"] == []
            again = client.delete(f"/api/v1/accounts/{account_id}", headers=auth(token))
            assert again.status_code == 404
    finally:
        asyncio.run(delete_users(url))


def test_foreign_user_cannot_delete_the_account() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    token_a, token_b, resolved = prepare(url)
    terminator = FakeTerminator()
    app = create_app(
        resolved,
        account_validator=FakeValidator(),
        account_terminator=terminator,
    )

    try:
        with TestClient(app) as client:
            app.state.redis = None
            created = client.post("/api/v1/accounts", json=payload(), headers=auth(token_a))
            account_id = created.json()["id"]

            foreign = client.delete(f"/api/v1/accounts/{account_id}", headers=auth(token_b))
            assert foreign.status_code == 404
            assert terminator.stopped == []
            assert asyncio.run(counts(url))[0] == 1

            owned = client.delete(f"/api/v1/accounts/{account_id}", headers=auth(token_a))
            assert owned.status_code == 204
    finally:
        asyncio.run(delete_users(url))
