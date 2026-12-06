"""Backtest result/trade APIs: artifact parity, downsampling, pagination and IDOR."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.backtest import BacktestArtifact, BacktestRun
from smart_api.models.user import User
from smart_api.services.backtest_results import (
    SCHEMA_VERSION,
    BacktestArtifactError,
    resolve_artifact,
)
from smart_core.config import Settings
from smart_engine.metrics import EquityPoint, Trade
from smart_engine.types import Side
from smart_marketdata.store import ParquetCandleStore
from smart_marketdata.types import Candle as MarketCandle
from smart_marketdata.types import Timeframe as MarketTimeframe
from smart_worker.artifacts import ArtifactWriter
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
OWNER_ID = 7801
OTHER_ID = 7802
NOW = datetime(2026, 12, 1, 0, 0, tzinfo=UTC)
POINTS = [
    EquityPoint(NOW + timedelta(hours=index), Decimal("1000") + Decimal(index))
    for index in range(120)
]
TRADES = [
    Trade(
        Side.BUY,
        NOW,
        NOW + timedelta(minutes=30),
        Decimal("10.5"),
        Decimal("1.5"),
        "EURUSD",
        Decimal("1.1000"),
        Decimal("1.1007"),
    ),
    Trade(
        Side.SELL, NOW + timedelta(hours=1), NOW + timedelta(hours=2), Decimal("-2"), None, "GBPUSD"
    ),
    Trade(
        Side.BUY,
        NOW + timedelta(hours=3),
        NOW + timedelta(hours=4),
        Decimal("4.25"),
        Decimal("0.5"),
        "EURUSD",
        Decimal("1.1010"),
        Decimal("1.1014"),
    ),
]
SUMMARY = {"net_profit": "12.75", "trades": 3}


class IntegrationSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def settings(url: str, data_dir: Path) -> IntegrationSettings:
    return IntegrationSettings.model_validate(
        {
            "app_env": "dev",
            "database_url": url,
            "jwt_secret": JWT_SECRET,
            "telegram_bot_token": BOT_TOKEN,
            "data_dir": str(data_dir),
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


async def seed(url: str, root: Path) -> tuple[UUID, UUID, str, str]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            owner = User(telegram_id=OWNER_ID, username="api_owner", language="en")
            other = User(telegram_id=OTHER_ID, username="api_other", language="en")
            session.add_all([owner, other])
            await session.flush()
            run = BacktestRun(
                user_id=owner.id,
                request_snapshot={
                    "symbols": ["EURUSD"],
                    "timeframe": "M15",
                    "start": NOW.isoformat(),
                    "end": (NOW + timedelta(hours=15)).isoformat(),
                },
                status="done",
                summary=SUMMARY,
                data_version="sha256:" + "b" * 64,
                finished_at=NOW + timedelta(hours=5),
            )
            session.add(run)
            await session.flush()

            store = ParquetCandleStore(root.parent / "candles", broker="paper")
            store.write(
                "EURUSD",
                MarketTimeframe.M15,
                [
                    MarketCandle(
                        symbol="EURUSD",
                        timeframe=MarketTimeframe.M15,
                        open_time=NOW + timedelta(minutes=15 * index),
                        open=Decimal("1.1000") + Decimal(index) / Decimal("10000"),
                        high=Decimal("1.1005") + Decimal(index) / Decimal("10000"),
                        low=Decimal("1.0995") + Decimal(index) / Decimal("10000"),
                        close=Decimal("1.1002") + Decimal(index) / Decimal("10000"),
                    )
                    for index in range(60)
                ],
            )

            writer = ArtifactWriter(root, run.id, now=lambda: NOW)
            paths = writer.write(POINTS, TRADES, SUMMARY)
            for kind in ("equity", "trades"):
                artifact = paths[kind]
                path = root / artifact.path
                session.add(
                    BacktestArtifact(
                        run_id=run.id,
                        kind=kind,
                        path=artifact.path,
                        size_bytes=path.stat().st_size,
                        content_hash="sha256:" + "a" * 64,
                    )
                )

            queued = BacktestRun(
                user_id=owner.id,
                request_snapshot={"symbols": ["EURUSD"]},
                status="queued",
            )
            session.add(queued)
            await session.commit()
            return (
                run.id,
                queued.id,
                create_access_token(owner.id, JWT_SECRET),
                create_access_token(other.id, JWT_SECRET),
            )
    finally:
        await engine.dispose()


def headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_resolve_artifact_rejects_path_escape(tmp_path: Path) -> None:
    root = tmp_path / "artifacts"
    root.mkdir()
    outside = tmp_path / "outside.parquet"
    outside.write_bytes(b"x")

    with pytest.raises(BacktestArtifactError):
        resolve_artifact(root, "../outside.parquet")


def test_result_matches_artifacts_and_downsamples(tmp_path: Path) -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    upgrade(url)
    asyncio.run(delete_users(url))
    root = tmp_path / "artifacts"
    run_id, _queued_id, token, _other = asyncio.run(seed(url, root))

    try:
        app = create_app(settings(url, tmp_path))
        with TestClient(app) as client:
            full = client.get(
                f"/api/v1/backtests/{run_id}/result?max_points=1000",
                headers=headers(token),
            )
            assert full.status_code == 200
            body = full.json()
            assert body["summary"] == SUMMARY
            assert body["schema_version"] == SCHEMA_VERSION
            assert body["status"] == "done"
            assert body["trades_total"] == 3
            assert body["equity"]["total_points"] == 120
            assert body["equity"]["stride"] == 1
            assert body["equity"]["downsampled"] is False
            points = body["equity"]["points"]
            assert len(points) == 120
            assert [Decimal(point["equity"]) for point in points] == [p.equity for p in POINTS]

            sampled = client.get(
                f"/api/v1/backtests/{run_id}/result?max_points=50",
                headers=headers(token),
            ).json()["equity"]
            assert sampled["downsampled"] is True
            assert sampled["stride"] == 3
            assert len(sampled["points"]) <= 50
            assert sampled["points"][-1]["time"] == points[-1]["time"]
    finally:
        asyncio.run(delete_users(url))


def test_trades_paginate_with_cursors(tmp_path: Path) -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    upgrade(url)
    asyncio.run(delete_users(url))
    root = tmp_path / "artifacts"
    run_id, _queued_id, token, _other = asyncio.run(seed(url, root))

    try:
        app = create_app(settings(url, tmp_path))
        with TestClient(app) as client:
            first = client.get(
                f"/api/v1/backtests/{run_id}/trades?limit=2",
                headers=headers(token),
            )
            assert first.status_code == 200
            body = first.json()
            assert body["total"] == 3
            assert body["next_cursor"] == 2
            assert [item["pnl"] for item in body["items"]] == ["10.5", "-2"]
            assert body["items"][0]["r_multiple"] == "1.5"
            assert body["items"][0]["entry_price"] == "1.1000"
            assert body["items"][0]["exit_price"] == "1.1007"
            assert body["items"][1]["r_multiple"] is None
            assert body["items"][1]["entry_price"] is None

            second = client.get(
                f"/api/v1/backtests/{run_id}/trades?cursor=2&limit=2",
                headers=headers(token),
            ).json()
            assert second["total"] == 3
            assert second["next_cursor"] is None
            assert [item["symbol"] for item in second["items"]] == ["EURUSD"]
    finally:
        asyncio.run(delete_users(url))


def test_candles_are_owned_and_downsampled(tmp_path: Path) -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    upgrade(url)
    asyncio.run(delete_users(url))
    root = tmp_path / "artifacts"
    run_id, queued_id, token, other_token = asyncio.run(seed(url, root))

    try:
        app = create_app(settings(url, tmp_path))
        with TestClient(app) as client:
            response = client.get(
                f"/api/v1/backtests/{run_id}/candles?max_points=50",
                headers=headers(token),
            )
            assert response.status_code == 200
            body = response.json()
            assert body["symbol"] == "EURUSD"
            assert body["timeframe"] == "M15"
            assert body["total_points"] == 60
            assert body["stride"] == 2
            assert body["downsampled"] is True
            assert len(body["candles"]) == 31
            assert body["candles"][-1]["close"] == "1.1061"

            foreign = client.get(
                f"/api/v1/backtests/{run_id}/candles",
                headers=headers(other_token),
            )
            assert foreign.status_code == 404
            unfinished = client.get(
                f"/api/v1/backtests/{queued_id}/candles",
                headers=headers(token),
            )
            assert unfinished.status_code == 409
    finally:
        asyncio.run(delete_users(url))


def test_foreign_and_unfinished_runs_are_rejected(tmp_path: Path) -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    upgrade(url)
    asyncio.run(delete_users(url))
    root = tmp_path / "artifacts"
    run_id, queued_id, token, other_token = asyncio.run(seed(url, root))

    try:
        app = create_app(settings(url, tmp_path))
        with TestClient(app) as client:
            for suffix in ("result", "trades"):
                foreign = client.get(
                    f"/api/v1/backtests/{run_id}/{suffix}",
                    headers=headers(other_token),
                )
                assert foreign.status_code == 404
                missing = client.get(
                    f"/api/v1/backtests/{uuid4()}/{suffix}",
                    headers=headers(other_token),
                )
                assert missing.status_code == 404
            unfinished = client.get(
                f"/api/v1/backtests/{queued_id}/result",
                headers=headers(token),
            )
            assert unfinished.status_code == 409
    finally:
        asyncio.run(delete_users(url))
