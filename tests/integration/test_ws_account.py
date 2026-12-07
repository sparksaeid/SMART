"""Account positions/equity WebSocket: auth, tenant scope, updates and heartbeat."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.user import User
from smart_api.schemas.account_stream import AccountUpdate, PositionUpdate
from smart_api.services.account_stream import StreamCredentials
from smart_brokers.types import BrokerAccountInfo
from smart_core.config import Settings
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from starlette.websockets import WebSocketDisconnect

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
USER_A = 8701
USER_B = 8702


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
            "account_stream_interval_seconds": 10,
            "account_stream_heartbeat_seconds": 10,
            **overrides,
        }
    )


class FakeValidator:
    async def validate(self, *, login: int, password: str, server: str) -> BrokerAccountInfo:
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


class FakeStream:
    def __init__(self, update: AccountUpdate | None = None) -> None:
        self.update = update

    async def read(self, account_id: UUID, credentials: StreamCredentials) -> AccountUpdate | None:
        return self.update


def update() -> AccountUpdate:
    return AccountUpdate(
        balance=Decimal("1000.00"),
        equity=Decimal("1001.50"),
        margin_used=Decimal("100.00"),
        free_margin=Decimal("901.50"),
        floating_pnl=Decimal("1.50"),
        currency="USD",
        leverage=100,
        trade_allowed=False,
        positions=[
            PositionUpdate(
                position_id="47572437",
                symbol="EURUSD",
                side="buy",
                volume=Decimal("0.01"),
                open_price=Decimal("1.08299"),
                current_price=Decimal("1.08310"),
                stop_loss=None,
                take_profit=Decimal("1.09"),
                floating_pnl=Decimal("0.11"),
                opened_at=datetime(2026, 12, 7, 8, 34, tzinfo=UTC),
            )
        ],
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
            user = User(telegram_id=telegram_id, username=f"ws_{telegram_id}", language="en")
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return str(user.id)
    finally:
        await engine.dispose()


def prepare(url: str, **overrides: Any) -> tuple[str, str, IntegrationSettings]:
    upgrade(url)
    asyncio.run(delete_users(url))
    user_a = asyncio.run(create_user(url, USER_A))
    user_b = asyncio.run(create_user(url, USER_B))
    return (
        create_access_token(user_a, JWT_SECRET),
        create_access_token(user_b, JWT_SECRET),
        settings(url, **overrides),
    )


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def create_account(client: TestClient, token: str) -> str:
    response = client.post(
        "/api/v1/accounts",
        json={
            "broker": "aron",
            "server": "AronMarkets-Demo",
            "login": 12345678,
            "password": "broker-password",
        },
        headers=auth(token),
    )
    assert response.status_code == 201
    return str(response.json()["id"])


def test_stream_sends_positions_pong_and_reconnect() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    token, _, resolved = prepare(url)
    app = create_app(
        resolved,
        account_validator=FakeValidator(),
        account_stream=FakeStream(update()),
    )

    try:
        with TestClient(app) as client:
            app.state.redis = None
            account_id = create_account(client, token)
            path = f"/api/v1/ws/accounts/{account_id}?token={token}"

            with client.websocket_connect(path) as socket:
                message = socket.receive_json()
                assert message["type"] == "account"
                assert message["positions"][0]["symbol"] == "EURUSD"
                assert message["positions"][0]["floating_pnl"] == "0.11"
                socket.send_text("ping")
                assert socket.receive_json()["type"] == "pong"

            with client.websocket_connect(path) as socket:
                assert socket.receive_json()["type"] == "account"
    finally:
        asyncio.run(delete_users(url))


def test_stream_rejects_foreign_and_invalid_tokens() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    token, foreign, resolved = prepare(url)
    app = create_app(
        resolved,
        account_validator=FakeValidator(),
        account_stream=FakeStream(update()),
    )

    try:
        with TestClient(app) as client:
            app.state.redis = None
            account_id = create_account(client, token)

            with (
                pytest.raises(WebSocketDisconnect) as caught,
                client.websocket_connect(f"/api/v1/ws/accounts/{account_id}?token={foreign}"),
            ):
                pass
            assert caught.value.code == 4404

            with (
                pytest.raises(WebSocketDisconnect) as caught,
                client.websocket_connect(f"/api/v1/ws/accounts/{account_id}?token=invalid"),
            ):
                pass
            assert caught.value.code == 4401
    finally:
        asyncio.run(delete_users(url))


def test_stream_sends_heartbeat_and_unavailable_state() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    token, _, resolved = prepare(
        url,
        account_stream_interval_seconds=10,
        account_stream_heartbeat_seconds=0.05,
    )
    app = create_app(
        resolved,
        account_validator=FakeValidator(),
        account_stream=FakeStream(None),
    )

    try:
        with TestClient(app) as client:
            app.state.redis = None
            account_id = create_account(client, token)
            path = f"/api/v1/ws/accounts/{account_id}?token={token}"
            with client.websocket_connect(path) as socket:
                assert socket.receive_json()["type"] == "unavailable"
                assert socket.receive_json()["type"] == "heartbeat"
    finally:
        asyncio.run(delete_users(url))
