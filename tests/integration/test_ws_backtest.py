"""Authenticated backtest WebSocket progress delivery."""

from __future__ import annotations

import asyncio
import os
import time
from datetime import UTC, datetime
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.backtest import BacktestRun
from smart_api.models.user import User
from smart_api.ws.hub import MemoryProgressHub
from smart_core.config import Settings
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from starlette.websockets import WebSocketDisconnect

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
OWNER_ID = 7701
OTHER_ID = 7702
NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)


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


def upgrade(url: str) -> None:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")


async def delete_users(url: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM users WHERE telegram_id IN (:owner, :other)"),
                {"owner": OWNER_ID, "other": OTHER_ID},
            )
    finally:
        await engine.dispose()


async def seed(url: str) -> tuple[UUID, str, str]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            owner = User(telegram_id=OWNER_ID, username="ws_owner", language="en")
            other = User(telegram_id=OTHER_ID, username="ws_other", language="en")
            session.add_all([owner, other])
            await session.flush()
            run = BacktestRun(
                user_id=owner.id,
                request_snapshot={"symbols": ["EURUSD"]},
                status="queued",
            )
            session.add(run)
            await session.commit()
            await session.refresh(run)
            return (
                run.id,
                create_access_token(owner.id, JWT_SECRET),
                create_access_token(other.id, JWT_SECRET),
            )
    finally:
        await engine.dispose()


def test_progress_is_delivered_and_foreign_users_are_rejected() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    upgrade(url)
    asyncio.run(delete_users(url))
    run_id, token, other_token = asyncio.run(seed(url))
    hub = MemoryProgressHub()
    app = create_app(settings(url), progress_hub=hub)

    try:
        with TestClient(app) as client:
            with client.websocket_connect(
                f"/api/v1/ws/backtests/{run_id}?token={token}"
            ) as websocket:
                for _ in range(100):
                    if hub.subscriber_count(run_id):
                        break
                    time.sleep(0.01)
                asyncio.run(hub.publish(run_id, {"progress": 42}))
                message = websocket.receive_json()
                if message.get("type") == "heartbeat":
                    asyncio.run(hub.publish(run_id, {"progress": 42}))
                    message = websocket.receive_json()
                assert message == {"progress": 42}

                asyncio.run(hub.publish(run_id, {"progress": 100, "status": "done"}))
                assert websocket.receive_json() == {"progress": 100, "status": "done"}

            with (
                pytest.raises(WebSocketDisconnect),
                client.websocket_connect(f"/api/v1/ws/backtests/{run_id}?token={other_token}"),
            ):
                pass
            with (
                pytest.raises(WebSocketDisconnect),
                client.websocket_connect(f"/api/v1/ws/backtests/{run_id}?token=invalid"),
            ):
                pass
    finally:
        asyncio.run(delete_users(url))
