"""Compare two finished backtests with metric deltas."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.backtest import BacktestRun
from smart_api.models.user import User
from smart_core.config import Settings
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
OWNER_ID = 8201
OTHER_ID = 8202
NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)

FIRST_SUMMARY = {
    "net_profit": "100.5",
    "return_pct": "1.005",
    "max_drawdown_pct": "2.5",
    "sharpe": "1.1",
    "sortino": "1.6",
    "profit_factor": "1.8",
    "win_rate": "55",
    "expectancy": "5.025",
    "trade_count": 20,
}
SECOND_SUMMARY = {
    "net_profit": "40",
    "return_pct": "0.4",
    "max_drawdown_pct": "1.25",
    "sharpe": "0.8",
    "sortino": "1.1",
    "profit_factor": None,
    "win_rate": "50",
    "expectancy": "2",
    "trade_count": 10,
}


class IntegrationSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def settings(url: str, tmp_path: Path) -> IntegrationSettings:
    return IntegrationSettings.model_validate(
        {
            "app_env": "dev",
            "database_url": url,
            "jwt_secret": JWT_SECRET,
            "telegram_bot_token": BOT_TOKEN,
            "data_dir": str(tmp_path),
        }
    )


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


def run(user_id: UUID, summary: dict[str, Any], status: str = "done") -> BacktestRun:
    return BacktestRun(
        user_id=user_id,
        request_snapshot={"symbols": ["EURUSD"], "timeframe": "M15"},
        status=status,
        summary=summary if status == "done" else None,
        finished_at=NOW if status == "done" else None,
    )


async def seed(url: str) -> tuple[UUID, UUID, UUID, UUID, str, str]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            owner = User(telegram_id=OWNER_ID, username="compare_owner", language="en")
            other = User(telegram_id=OTHER_ID, username="compare_other", language="en")
            session.add_all([owner, other])
            await session.flush()
            first = run(owner.id, FIRST_SUMMARY)
            second = run(owner.id, SECOND_SUMMARY)
            queued = run(owner.id, {}, status="queued")
            foreign = run(other.id, FIRST_SUMMARY)
            session.add_all([first, second, queued, foreign])
            await session.commit()
            return (
                first.id,
                second.id,
                queued.id,
                foreign.id,
                create_access_token(owner.id, JWT_SECRET),
                create_access_token(other.id, JWT_SECRET),
            )
    finally:
        await engine.dispose()


def data_url() -> str:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    return url


def headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_compare_returns_ordered_deltas(tmp_path: Path) -> None:
    url = data_url()
    asyncio.run(delete_users(url))
    first, second, _queued, _foreign, token, _other = asyncio.run(seed(url))
    try:
        with TestClient(create_app(settings(url, tmp_path))) as client:
            response = client.post(
                "/api/v1/backtests/compare",
                json={"run_ids": [str(first), str(second)]},
                headers=headers(token),
            )
            assert response.status_code == 200
            body = response.json()
            assert [run["run_id"] for run in body["runs"]] == [str(first), str(second)]
            assert body["runs"][0]["symbol"] == "EURUSD"
            assert body["deltas"]["net_profit"] == {
                "first": "100.5",
                "second": "40",
                "delta": "-60.5",
            }
            assert body["deltas"]["trade_count"]["delta"] == "-10"
            assert body["deltas"]["profit_factor"] == {
                "first": "1.8",
                "second": None,
                "delta": None,
            }
    finally:
        asyncio.run(delete_users(url))


def test_compare_rejects_duplicate_foreign_and_unfinished(tmp_path: Path) -> None:
    url = data_url()
    asyncio.run(delete_users(url))
    first, _second, queued, foreign, token, _other = asyncio.run(seed(url))
    try:
        with TestClient(create_app(settings(url, tmp_path))) as client:
            duplicate = client.post(
                "/api/v1/backtests/compare",
                json={"run_ids": [str(first), str(first)]},
                headers=headers(token),
            )
            assert duplicate.status_code == 422

            missing = client.post(
                "/api/v1/backtests/compare",
                json={"run_ids": [str(first), str(foreign)]},
                headers=headers(token),
            )
            assert missing.status_code == 404

            unfinished = client.post(
                "/api/v1/backtests/compare",
                json={"run_ids": [str(first), str(queued)]},
                headers=headers(token),
            )
            assert unfinished.status_code == 409

            assert (
                client.post(
                    "/api/v1/backtests/compare",
                    json={"run_ids": [str(first)]},
                    headers=headers(token),
                ).status_code
                == 422
            )
    finally:
        asyncio.run(delete_users(url))
