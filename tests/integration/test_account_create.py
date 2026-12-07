"""Account validation and creation: encryption, limits and friendly failures."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.account import AccountCredential, BrokerAccount
from smart_api.models.user import User
from smart_api.services.broker_accounts import enforce_validation_limit
from smart_brokers.errors import AuthError, BrokerTimeout
from smart_brokers.types import BrokerAccountInfo
from smart_core.config import Settings
from smart_core.crypto import CredentialCipher, CredentialEnvelope
from smart_core.errors import AppError, ErrorCode
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
TELEGRAM_ID = 8401
LOGIN = 12345678
PASSWORD = "broker-password"


class IntegrationSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def settings(database_url: str, **overrides: Any) -> IntegrationSettings:
    return IntegrationSettings.model_validate(
        {
            "app_env": "dev",
            "database_url": database_url,
            "jwt_secret": JWT_SECRET,
            "telegram_bot_token": BOT_TOKEN,
            "credential_master_key": "test-master-key",
            "max_accounts_per_user": 2,
            "account_validation_per_minute": 2,
            **overrides,
        }
    )


class FakeValidator:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[tuple[int, str, str]] = []

    async def validate(self, *, login: int, password: str, server: str) -> BrokerAccountInfo:
        self.calls.append((login, password, server))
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


async def create_user(url: str) -> str:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = User(telegram_id=TELEGRAM_ID, username="accounts", language="en")
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return str(user.id)
    finally:
        await engine.dispose()


async def count_accounts(url: str) -> int:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            value = await connection.scalar(select(func.count()).select_from(BrokerAccount))
            return int(value or 0)
    finally:
        await engine.dispose()


async def read_account(url: str) -> tuple[BrokerAccount, list[AccountCredential]]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            account = await session.scalar(select(BrokerAccount))
            assert account is not None
            credentials = list(
                (
                    await session.scalars(
                        select(AccountCredential).where(AccountCredential.account_id == account.id)
                    )
                ).all()
            )
            return account, credentials
    finally:
        await engine.dispose()


def payload(**overrides: Any) -> dict[str, Any]:
    return {
        "broker": "aron",
        "server": "AronMarkets-Demo",
        "login": LOGIN,
        "password": PASSWORD,
        **overrides,
    }


def prepare(url: str) -> tuple[str, IntegrationSettings]:
    upgrade(url)
    asyncio.run(delete_user(url))
    user_id = asyncio.run(create_user(url))
    return create_access_token(user_id, JWT_SECRET), settings(url)


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_validate_returns_masked_info_without_saving() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    token, resolved = prepare(url)
    validator = FakeValidator()
    app = create_app(resolved, account_validator=validator)

    try:
        with TestClient(app) as client:
            app.state.redis = None
            response = client.post(
                "/api/v1/accounts/validate",
                json=payload(),
                headers=auth(token),
            )
        assert response.status_code == 200
        body = response.json()
        assert body["login_masked"] == "••••5678"
        assert body["currency"] == "USD"
        assert Decimal(body["balance"]) == Decimal("1000.00")
        assert body["leverage"] == 100
        assert validator.calls == [(LOGIN, PASSWORD, "AronMarkets-Demo")]
        assert asyncio.run(count_accounts(url)) == 0
    finally:
        asyncio.run(delete_user(url))


def test_create_stores_only_ciphertext_and_masks_the_login() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    token, resolved = prepare(url)
    validator = FakeValidator()
    app = create_app(resolved, account_validator=validator)

    try:
        with TestClient(app) as client:
            app.state.redis = None
            response = client.post("/api/v1/accounts", json=payload(), headers=auth(token))
        assert response.status_code == 201
        body = response.json()
        assert body["login_masked"] == "••••5678"
        assert body["access_level"] == "investor"
        assert body["mode"] == "monitor"
        assert body["status"] == "connected"

        account, credentials = asyncio.run(read_account(url))
        assert account.login_masked == "••••5678"
        assert len(credentials) == 2
        stored = " ".join(str(item.envelope) for item in credentials)
        assert PASSWORD not in stored
        assert str(LOGIN) not in stored

        cipher = CredentialCipher.from_settings(resolved)
        envelopes = {item.kind: CredentialEnvelope.from_dict(item.envelope) for item in credentials}
        aad = f"account:{account.id}"
        assert cipher.decrypt(envelopes["login"], aad=aad) == str(LOGIN)
        assert cipher.decrypt(envelopes["password"], aad=aad) == PASSWORD
    finally:
        asyncio.run(delete_user(url))


def test_wrong_password_is_friendly_and_saves_nothing() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    token, resolved = prepare(url)
    validator = FakeValidator(AuthError("Authorization failed"))
    app = create_app(resolved, account_validator=validator)

    try:
        with TestClient(app) as client:
            app.state.redis = None
            response = client.post("/api/v1/accounts", json=payload(), headers=auth(token))
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "broker_auth"
        assert asyncio.run(count_accounts(url)) == 0
    finally:
        asyncio.run(delete_user(url))


def test_timeout_maps_to_a_gateway_timeout() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    token, resolved = prepare(url)
    validator = FakeValidator(BrokerTimeout("MT5 did not answer"))
    app = create_app(resolved, account_validator=validator)

    try:
        with TestClient(app) as client:
            app.state.redis = None
            response = client.post(
                "/api/v1/accounts/validate",
                json=payload(),
                headers=auth(token),
            )
        assert response.status_code == 504
        assert response.json()["error"]["code"] == "broker_timeout"
    finally:
        asyncio.run(delete_user(url))


def test_account_limit_is_enforced_before_validation() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    token, resolved = prepare(url)
    validator = FakeValidator()
    app = create_app(resolved, account_validator=validator)

    try:
        with TestClient(app) as client:
            app.state.redis = None
            assert (
                client.post("/api/v1/accounts", json=payload(), headers=auth(token)).status_code
                == 201
            )
            assert (
                client.post("/api/v1/accounts", json=payload(), headers=auth(token)).status_code
                == 201
            )
            blocked = client.post("/api/v1/accounts", json=payload(), headers=auth(token))
        assert blocked.status_code == 409
        assert blocked.json()["error"]["code"] == "account_limit"
        assert len(validator.calls) == 2
        assert asyncio.run(count_accounts(url)) == 2
    finally:
        asyncio.run(delete_user(url))


class FakeRedis:
    def __init__(self) -> None:
        self.counts: dict[str, int] = {}

    async def incr(self, key: str) -> int:
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]

    async def expire(self, key: str, seconds: int) -> bool:
        return True

    async def ttl(self, key: str) -> int:
        return 42


def test_validation_rate_limit_is_per_user() -> None:
    redis = FakeRedis()
    user_id = uuid4()

    async def run() -> None:
        await enforce_validation_limit(redis, user_id=user_id, limit=2, window_seconds=60)
        await enforce_validation_limit(redis, user_id=user_id, limit=2, window_seconds=60)
        with pytest.raises(AppError) as caught:
            await enforce_validation_limit(redis, user_id=user_id, limit=2, window_seconds=60)
        assert caught.value.code == ErrorCode.RATE_LIMITED
        assert caught.value.status_code == 429

    asyncio.run(run())
