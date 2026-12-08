"""Backtest-both submits two version runs with shared market inputs."""

from __future__ import annotations

import asyncio
import json
import os
from datetime import UTC, datetime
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
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
OWNER_ID = 7911
OTHER_ID = 7912
STRATEGY_KEY = "test_compare_versions"
NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
JAN = datetime(2026, 1, 1, tzinfo=UTC)
FEB = datetime(2026, 2, 1, tzinfo=UTC)

SCHEMA_ONE = {
    "type": "object",
    "properties": {"lookback": {"type": "integer"}, "old_fast": {"type": "integer"}},
}
SCHEMA_TWO = {
    "type": "object",
    "properties": {
        "lookback": {"type": "integer"},
        "threshold": {"type": "number", "default": 0.5},
        "fast": {"type": "integer", "x-renamed-from": "old_fast"},
    },
}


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
                strategy = Strategy(key=STRATEGY_KEY, name="Compare")
                session.add(strategy)
                await session.flush()
            current = await session.scalar(
                select(StrategyVersion).where(
                    StrategyVersion.strategy_id == strategy.id,
                    StrategyVersion.version == "1.0.0",
                )
            )
            if current is None:
                current = StrategyVersion(
                    strategy_id=strategy.id,
                    version="1.0.0",
                    changelog_en="Initial.",
                    changelog_fa="اولیه.",
                    params_schema=SCHEMA_ONE,
                    defaults={"lookback": 20, "old_fast": 10},
                    min_engine_version="1.0.0",
                    content_hash="sha256:" + "a" * 64,
                    status="published",
                    published_at=NOW,
                )
                session.add(current)
                await session.flush()
            candidate = await session.scalar(
                select(StrategyVersion).where(
                    StrategyVersion.strategy_id == strategy.id,
                    StrategyVersion.version == "1.1.0",
                )
            )
            if candidate is None:
                candidate = StrategyVersion(
                    strategy_id=strategy.id,
                    version="1.1.0",
                    changelog_en="Next.",
                    changelog_fa="بعدی.",
                    params_schema=SCHEMA_TWO,
                    defaults={"lookback": 30, "threshold": 0.5, "fast": 12},
                    min_engine_version="1.0.0",
                    content_hash="sha256:" + "b" * 64,
                    status="published",
                    published_at=NOW,
                )
                session.add(candidate)
                await session.flush()
            owner = User(telegram_id=OWNER_ID, username="compare_owner", language="en")
            other = User(telegram_id=OTHER_ID, username="compare_other", language="en")
            session.add_all([owner, other])
            await session.flush()
            instance = StrategyInstance(
                user_id=owner.id,
                strategy_version_id=current.id,
                name="Compare 1.0.0",
                params={"lookback": 20, "old_fast": 10},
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


def headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def data_url() -> str:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    return url


def snapshots(url: str, run_ids: list[str]) -> dict[str, dict[str, Any]]:
    async def load() -> dict[str, dict[str, Any]]:
        engine = create_async_engine(url, poolclass=NullPool)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with factory() as session:
                result: dict[str, dict[str, Any]] = {}
                for run_id in run_ids:
                    run = await session.get(BacktestRun, UUID(run_id))
                    assert run is not None
                    result[run_id] = dict(run.request_snapshot or {})
                return result
        finally:
            await engine.dispose()

    return asyncio.run(load())


def test_compare_versions_requires_a_prior_period(tmp_path: Path) -> None:
    url = data_url()
    upgrade(url)
    asyncio.run(delete_rows(url))
    seed_manifest(tmp_path)
    instance_id, token, _other = asyncio.run(seed(url))
    queue = MemoryBacktestQueue()

    try:
        with TestClient(create_app(settings(url, tmp_path), backtest_queue=queue)) as client:
            response = client.post(
                f"/api/v1/instances/{instance_id}/compare-versions",
                json={},
                headers=headers(token),
            )
            assert response.status_code == 409
            assert response.json()["error"]["details"]["reason"] == "no_previous_run"
            assert queue.jobs == []
    finally:
        asyncio.run(delete_rows(url))


def test_compare_versions_submits_shared_inputs_and_migrated_params(tmp_path: Path) -> None:
    url = data_url()
    upgrade(url)
    asyncio.run(delete_rows(url))
    seed_manifest(tmp_path)
    instance_id, token, other_token = asyncio.run(seed(url))
    queue = MemoryBacktestQueue()

    try:
        with TestClient(create_app(settings(url, tmp_path), backtest_queue=queue)) as client:
            response = client.post(
                f"/api/v1/instances/{instance_id}/compare-versions",
                json={"start": JAN.isoformat(), "end": FEB.isoformat()},
                headers=headers(token),
            )
            assert response.status_code == 202
            body = response.json()
            current_id = body["current_run_id"]
            candidate_id = body["candidate_run_id"]
            assert current_id != candidate_id
            assert body["current_cached"] is False
            assert body["candidate_cached"] is False
            assert len(queue.jobs) == 2

            foreign = client.post(
                f"/api/v1/instances/{instance_id}/compare-versions",
                json={"start": JAN.isoformat(), "end": FEB.isoformat()},
                headers=headers(other_token),
            )
            assert foreign.status_code == 404

        runs = snapshots(url, [current_id, candidate_id])
        current = runs[current_id]
        candidate = runs[candidate_id]
        for field in ("symbols", "timeframe", "start", "end", "initial_balance", "leverage"):
            assert current[field] == candidate[field]
        assert current["strategy"]["version"] == "1.0.0"
        assert candidate["strategy"]["version"] == "1.1.0"
        assert current["strategy"]["params"] == {"lookback": 20, "old_fast": 10}
        assert candidate["strategy"]["params"] == {
            "lookback": 20,
            "threshold": 0.5,
            "fast": 10,
        }
        assert current["strategy"]["strategy_key"] == STRATEGY_KEY
    finally:
        asyncio.run(delete_rows(url))
