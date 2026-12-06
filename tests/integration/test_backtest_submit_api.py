"""Backtest submit, list, status, cache, limits and cancel APIs."""

from __future__ import annotations

import asyncio
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.backtest import BacktestRun
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.services.backtest_queue import MemoryBacktestQueue
from smart_core.config import Settings
from smart_marketdata.coverage import Coverage, CoverageRange, Manifest
from smart_marketdata.types import Timeframe
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
OWNER_ID = 7901
OTHER_ID = 7902
STRATEGY_KEY = "test_submit"
NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
JAN = datetime(2026, 1, 1, tzinfo=UTC)
FEB = datetime(2026, 2, 1, tzinfo=UTC)
MAR = datetime(2026, 3, 1, tzinfo=UTC)


class FakeRedis:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        del ex
        self.values[key] = value


class IntegrationSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def settings(url: str, data_dir: Path, **overrides: Any) -> IntegrationSettings:
    values: dict[str, Any] = {
        "app_env": "dev",
        "database_url": url,
        "jwt_secret": JWT_SECRET,
        "telegram_bot_token": BOT_TOKEN,
        "data_dir": str(data_dir),
    }
    values.update(overrides)
    return IntegrationSettings.model_validate(values)


def upgrade(url: str) -> None:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")


async def delete_rows(url: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            await session.execute(
                text("DELETE FROM users WHERE telegram_id IN (:owner, :other)"),
                {"owner": OWNER_ID, "other": OTHER_ID},
            )
            await session.commit()
    finally:
        await engine.dispose()


def seed_manifest(root: Path) -> None:
    coverage = Coverage(
        symbol="EURUSD",
        timeframe=Timeframe.M15,
        ranges=(CoverageRange(JAN, FEB),),
        rows=100,
        last_sync=NOW,
    )
    manifest = Manifest(broker="paper", entries={"EURUSD:M15": coverage})
    path = root / "manifests" / "paper" / "EURUSD-M15.json"
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps({**manifest.as_dict(), "data_version": manifest.data_version}),
        encoding="utf-8",
    )


async def seed(url: str) -> tuple[UUID, str, str]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            strategy = await session.scalar(select(Strategy).where(Strategy.key == STRATEGY_KEY))
            if strategy is None:
                strategy = Strategy(key=STRATEGY_KEY, name="Test")
                session.add(strategy)
                await session.flush()
            version = await session.scalar(
                select(StrategyVersion).where(
                    StrategyVersion.strategy_id == strategy.id,
                    StrategyVersion.version == "1.0.0",
                )
            )
            if version is None:
                version = StrategyVersion(
                    strategy_id=strategy.id,
                    version="1.0.0",
                    changelog_en="Initial.",
                    changelog_fa="اولیه.",
                    params_schema={
                        "type": "object",
                        "properties": {"lookback": {"type": "integer"}},
                    },
                    defaults={"lookback": 20},
                    min_engine_version="1.0.0",
                    content_hash="sha256:" + "a" * 64,
                    status="published",
                    published_at=NOW,
                )
                session.add(version)
                await session.flush()
            owner = User(telegram_id=OWNER_ID, username="submit_owner", language="en")
            other = User(telegram_id=OTHER_ID, username="submit_other", language="en")
            session.add_all([owner, other])
            await session.flush()
            instance = StrategyInstance(
                user_id=owner.id,
                strategy_version_id=version.id,
                name="Test 1.0.0",
                params={"lookback": 20},
                symbols=["EURUSD"],
                timeframe="M15",
                status="draft",
            )
            session.add(instance)
            await session.commit()
            await session.refresh(instance)
            return (
                instance.id,
                create_access_token(owner.id, JWT_SECRET),
                create_access_token(other.id, JWT_SECRET),
            )
    finally:
        await engine.dispose()


async def mark_done(url: str, run_id: UUID) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            run = await session.get(BacktestRun, run_id)
            assert run is not None
            run.status = "done"
            run.progress = 100
            run.summary = {"net_profit": "1.5"}
            run.finished_at = NOW
            await session.commit()
    finally:
        await engine.dispose()


async def run_count(url: str) -> int:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            return int(
                await connection.scalar(
                    select(func.count())
                    .select_from(BacktestRun)
                    .join(User, User.id == BacktestRun.user_id)
                    .where(User.telegram_id == OWNER_ID)
                )
                or 0
            )
    finally:
        await engine.dispose()


def headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def body(
    instance_id: UUID,
    *,
    start: datetime = JAN,
    end: datetime = FEB,
    key: str | None = None,
    symbols: list[str] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "instance_id": str(instance_id),
        "symbols": symbols or ["EURUSD"],
        "timeframe": "M15",
        "start": start.isoformat(),
        "end": end.isoformat(),
    }
    if key:
        payload["idempotency_key"] = key
    return payload


def data_url() -> str:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    return url


def test_submit_is_idempotent_and_lists_owned_runs(tmp_path: Path) -> None:
    url = data_url()
    upgrade(url)
    asyncio.run(delete_rows(url))
    seed_manifest(tmp_path)
    instance_id, token, other_token = asyncio.run(seed(url))
    queue = MemoryBacktestQueue()

    try:
        with TestClient(create_app(settings(url, tmp_path), backtest_queue=queue)) as client:
            first = client.post(
                "/api/v1/backtests",
                json=body(instance_id, key="same-key"),
                headers=headers(token),
            )
            assert first.status_code == 202
            submitted = first.json()
            assert submitted["status"] == "queued"
            assert submitted["cached"] is False
            assert len(submitted["cache_key"]) == 71
            run_id = submitted["run_id"]

            repeated = client.post(
                "/api/v1/backtests",
                json=body(instance_id, key="same-key"),
                headers=headers(token),
            )
            assert repeated.json()["run_id"] == run_id
            assert len(queue.jobs) == 1
            assert queue.jobs[0][0] == UUID(run_id)

            status = client.get(f"/api/v1/backtests/{run_id}", headers=headers(token))
            assert status.status_code == 200
            assert status.json()["progress"] == 0
            assert status.json()["data_version"].startswith("sha256:")
            assert status.json()["simulated_at"] is None

            listing = client.get("/api/v1/backtests", headers=headers(token)).json()
            assert [item["id"] for item in listing["items"]] == [run_id]
            assert listing["next_cursor"] is None

            foreign_list = client.get("/api/v1/backtests", headers=headers(other_token)).json()
            assert foreign_list["items"] == []
            foreign = client.get(f"/api/v1/backtests/{run_id}", headers=headers(other_token))
            assert foreign.status_code == 404
    finally:
        asyncio.run(delete_rows(url))


def test_coverage_and_limits_are_explained(tmp_path: Path) -> None:
    url = data_url()
    upgrade(url)
    asyncio.run(delete_rows(url))
    seed_manifest(tmp_path)
    instance_id, token, _other = asyncio.run(seed(url))

    try:
        queue = MemoryBacktestQueue()
        with TestClient(create_app(settings(url, tmp_path), backtest_queue=queue)) as client:
            uncovered = client.post(
                "/api/v1/backtests",
                json=body(instance_id, end=MAR),
                headers=headers(token),
            )
            assert uncovered.status_code == 422
            details = uncovered.json()["error"]["details"]
            assert details["reason"] == "insufficient_coverage"
            assert details["available_to"].startswith("2026-02-01")
            assert queue.jobs == []
            assert asyncio.run(run_count(url)) == 0

            multi = client.post(
                "/api/v1/backtests",
                json=body(instance_id, symbols=["EURUSD", "GBPUSD"]),
                headers=headers(token),
            )
            assert multi.status_code == 422
            assert multi.json()["error"]["details"]["reason"] == "single_symbol_only"

        limited = settings(url, tmp_path, backtest_max_concurrent_per_user=1)
        with TestClient(create_app(limited, backtest_queue=queue)) as client:
            assert (
                client.post(
                    "/api/v1/backtests", json=body(instance_id), headers=headers(token)
                ).status_code
                == 202
            )
            rejected = client.post(
                "/api/v1/backtests",
                json=body(instance_id, start=JAN + timedelta(hours=1)),
                headers=headers(token),
            )
            assert rejected.status_code == 409
            assert rejected.json()["error"]["details"]["reason"] == "concurrency_limit"
            assert len(queue.jobs) == 1
    finally:
        asyncio.run(delete_rows(url))


def test_cache_hit_cancel_and_terminal_cancel(tmp_path: Path) -> None:
    url = data_url()
    upgrade(url)
    asyncio.run(delete_rows(url))
    seed_manifest(tmp_path)
    instance_id, token, other_token = asyncio.run(seed(url))
    queue = MemoryBacktestQueue()

    try:
        app = create_app(settings(url, tmp_path), backtest_queue=queue)
        with TestClient(app) as client:
            run_id = client.post(
                "/api/v1/backtests", json=body(instance_id), headers=headers(token)
            ).json()["run_id"]
            asyncio.run(mark_done(url, UUID(run_id)))

            cached = client.post(
                "/api/v1/backtests", json=body(instance_id), headers=headers(token)
            ).json()
            assert cached["run_id"] == run_id
            assert cached["cached"] is True
            assert cached["summary"] == {"net_profit": "1.5"}
            assert len(queue.jobs) == 1
            assert asyncio.run(run_count(url)) == 1

            active = client.post(
                "/api/v1/backtests",
                json=body(instance_id, start=JAN + timedelta(hours=1)),
                headers=headers(token),
            ).json()["run_id"]
            fake_redis = FakeRedis()
            app.state.redis = fake_redis
            canceled = client.post(f"/api/v1/backtests/{active}/cancel", headers=headers(token))
            assert canceled.status_code == 200
            assert canceled.json()["accepted"] is True
            assert fake_redis.values == {f"backtest:cancel:{active}": "1"}

            done = client.post(f"/api/v1/backtests/{run_id}/cancel", headers=headers(token))
            assert done.json()["accepted"] is False
            assert done.json()["status"] == "done"

            foreign = client.post(
                f"/api/v1/backtests/{active}/cancel", headers=headers(other_token)
            )
            assert foreign.status_code == 404
    finally:
        asyncio.run(delete_rows(url))
