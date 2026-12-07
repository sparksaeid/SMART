"""Paper instance WebSocket: snapshot, reconnect and tenant rejection."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.paper import EquityPoint, PaperEvent
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.trade import Trade
from smart_api.models.user import User
from smart_core.config import Settings
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from starlette.websockets import WebSocketDisconnect

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
USER_A = 7221
USER_B = 7222
NOW = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["lookback"],
    "properties": {"lookback": {"type": "integer", "minimum": 1, "default": 20}},
}


class IntegrationSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def settings(database_url: str, **overrides: Any) -> IntegrationSettings:
    return IntegrationSettings.model_validate(
        {
            "app_env": "dev",
            "database_url": database_url,
            "jwt_secret": JWT_SECRET,
            "telegram_bot_token": BOT_TOKEN,
            "instance_stream_interval_seconds": 10,
            **overrides,
        }
    )


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def seed_strategy(url: str, key: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            strategy = Strategy(key=key, name="WS Paper", description="WS paper test.")
            session.add(strategy)
            await session.flush()
            session.add(
                StrategyVersion(
                    strategy_id=strategy.id,
                    version="1.0.0",
                    status="published",
                    published_at=NOW,
                    changelog_en="Initial.",
                    changelog_fa="اولیه.",
                    params_schema=SCHEMA,
                    defaults={"lookback": 20},
                    min_engine_version="1.0.0",
                    content_hash="sha256:" + "c" * 64,
                )
            )
            await session.commit()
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


def prepare(url: str, **overrides: Any) -> tuple[str, str, str, IntegrationSettings]:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    asyncio.run(delete_users(url))
    key = f"ws_paper_{uuid4().hex[:8]}"
    asyncio.run(seed_strategy(url, key))
    user_a = asyncio.run(create_user(url, USER_A))
    user_b = asyncio.run(create_user(url, USER_B))
    return (
        key,
        create_access_token(user_a, JWT_SECRET),
        create_access_token(user_b, JWT_SECRET),
        settings(url, **overrides),
    )


def payload(key: str) -> dict[str, Any]:
    return {
        "strategy_key": key,
        "version": "1.0.0",
        "params": {"lookback": 20},
        "symbols": ["eurusd"],
        "timeframe": "M15",
    }


async def seed_runtime(url: str, instance_id: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = await session.scalar(select(User).where(User.telegram_id == USER_A))
            assert user is not None
            session.add_all(
                [
                    Trade(
                        user_id=user.id,
                        instance_id=UUID(instance_id),
                        source="paper",
                        ticket="ord-000001",
                        symbol="EURUSD",
                        side="buy",
                        volume=Decimal("0.10"),
                        open_time=NOW,
                        open_price=Decimal("1.10000"),
                    ),
                    EquityPoint(
                        user_id=user.id,
                        instance_id=UUID(instance_id),
                        source="paper",
                        recorded_at=NOW,
                        balance=Decimal("10010"),
                        equity=Decimal("10012"),
                    ),
                    PaperEvent(
                        user_id=user.id,
                        instance_id=UUID(instance_id),
                        type="decision",
                        payload={"symbol": "EURUSD"},
                    ),
                ]
            )
            await session.commit()
    finally:
        await engine.dispose()


def receive_type(socket: Any, kind: str) -> dict[str, Any]:
    for _ in range(10):
        message = socket.receive_json()
        if message["type"] == kind:
            return cast(dict[str, Any], message)
    raise AssertionError(f"no {kind} message")


def test_instance_stream_snapshot_and_reconnect() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    key, token, _, resolved = prepare(url)

    try:
        with TestClient(create_app(resolved)) as client:
            created = client.post("/api/v1/instances", json=payload(key), headers=auth(token))
            instance_id = created.json()["id"]
            started = client.post(f"/api/v1/instances/{instance_id}/start", headers=auth(token))
            assert started.json()["paper_status"] == "running"
            asyncio.run(seed_runtime(url, instance_id))
            path = f"/api/v1/ws/instances/{instance_id}?token={token}"

            with client.websocket_connect(path) as socket:
                update = receive_type(socket, "instance")
                assert update["paper_status"] == "running"
                assert update["positions"][0]["symbol"] == "EURUSD"
                assert update["equity"] == "10012.00000000"
                assert update["decisions"][0]["message"] == "Strategy decision"
                socket.send_text("ping")
                assert receive_type(socket, "pong")["type"] == "pong"

            with client.websocket_connect(path) as socket:
                again = receive_type(socket, "instance")
                assert again["id"] == instance_id
                assert again["positions"][0]["volume"] == "0.10000000"
    finally:
        asyncio.run(delete_users(url))


def test_instance_stream_rejects_foreign_and_invalid_tokens() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    key, token, foreign, resolved = prepare(url)

    try:
        with TestClient(create_app(resolved)) as client:
            created = client.post("/api/v1/instances", json=payload(key), headers=auth(token))
            instance_id = created.json()["id"]

            with (
                pytest.raises(WebSocketDisconnect) as caught,
                client.websocket_connect(f"/api/v1/ws/instances/{instance_id}?token={foreign}"),
            ):
                pass
            assert caught.value.code == 4404

            with (
                pytest.raises(WebSocketDisconnect) as caught,
                client.websocket_connect(f"/api/v1/ws/instances/{instance_id}?token=invalid"),
            ):
                pass
            assert caught.value.code == 4401
    finally:
        asyncio.run(delete_users(url))
