"""Admin health aggregates metrics and exposes failing components."""

from __future__ import annotations

import asyncio
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from redis.asyncio import Redis
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.account import BrokerAccount
from smart_api.models.backtest import BacktestRun
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.services.health import platform_health
from smart_core.config import Settings
from smart_core.health import WORKER_HEALTH_KEY
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
ADMIN_ID = 8701
USER_ID = 8702
SUSPENDED_ID = 8703
NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)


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


class FakeRedis:
    def __init__(
        self,
        *,
        heartbeat: datetime | None = NOW,
        depth: int = 4,
        fail: bool = False,
    ) -> None:
        self.heartbeat = heartbeat
        self.depth = depth
        self.fail = fail

    async def ping(self) -> bool:
        if self.fail:
            raise ConnectionError("redis down")
        return True

    async def zcard(self, key: str) -> int:
        del key
        return self.depth

    async def get(self, key: str) -> str | None:
        assert key == WORKER_HEALTH_KEY
        if self.heartbeat is None:
            return None
        return json.dumps({"at": self.heartbeat.isoformat(), "pid": 1, "queue": "arq:queue"})


def database_url() -> str:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    return url


def upgrade(url: str) -> None:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")


def seed_health_files(root: Path) -> None:
    health = root / "health" / "paper"
    health.mkdir(parents=True)
    for symbol, timeframe, status in (
        ("EURUSD", "M15", "ok"),
        ("XAUUSD", "M15", "failed"),
    ):
        (health / f"{symbol}-{timeframe}.json").write_text(
            json.dumps(
                {
                    "broker": "paper",
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "status": status,
                    "rows": 100,
                    "quality_flags": [],
                    "last_sync": NOW.isoformat(),
                    "error": None if status == "ok" else "provider timeout",
                }
            ),
            encoding="utf-8",
        )


async def cleanup(url: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            await session.execute(
                delete(User).where(User.telegram_id.in_((ADMIN_ID, USER_ID, SUSPENDED_ID)))
            )
            await session.commit()
    finally:
        await engine.dispose()


async def seed(url: str) -> str:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            await session.execute(
                delete(User).where(User.telegram_id.in_((ADMIN_ID, USER_ID, SUSPENDED_ID)))
            )
            admin = User(
                telegram_id=ADMIN_ID,
                username="health_admin",
                language="en",
                role="admin",
            )
            owner = User(telegram_id=USER_ID, username="health_owner", language="en")
            other = User(
                telegram_id=SUSPENDED_ID,
                username="health_suspended",
                language="en",
                status="suspended",
            )
            strategy = Strategy(
                key=f"health_{uuid4().hex[:8]}",
                name="Health",
                description="Health.",
            )
            session.add_all([admin, owner, other, strategy])
            await session.flush()
            version = StrategyVersion(
                strategy_id=strategy.id,
                version="1.0.0",
                status="published",
                published_at=NOW,
                changelog_en="Initial.",
                changelog_fa="اولیه.",
                params_schema={"type": "object", "properties": {}},
                defaults={},
                min_engine_version="1.0.0",
                content_hash="sha256:" + "a" * 64,
            )
            session.add(version)
            await session.flush()
            instances = [
                StrategyInstance(
                    user_id=owner.id,
                    strategy_version_id=version.id,
                    name="Running",
                    params={},
                    symbols=["EURUSD"],
                    timeframe="M15",
                    status="active",
                    paper_status="running",
                ),
                StrategyInstance(
                    user_id=owner.id,
                    strategy_version_id=version.id,
                    name="Paused",
                    params={},
                    symbols=["EURUSD"],
                    timeframe="M15",
                    status="active",
                    paper_status="paused",
                ),
                StrategyInstance(
                    user_id=owner.id,
                    strategy_version_id=version.id,
                    name="Draft",
                    params={},
                    symbols=["EURUSD"],
                    timeframe="M15",
                    status="draft",
                    paper_status="stopped",
                ),
            ]
            session.add_all(instances)
            session.add_all(
                [
                    BacktestRun(
                        user_id=owner.id,
                        status="queued",
                        strategy_instance_id=instances[0].id,
                    ),
                    BacktestRun(
                        user_id=owner.id,
                        status="running",
                        strategy_instance_id=instances[0].id,
                    ),
                    BacktestRun(
                        user_id=owner.id,
                        status="done",
                        strategy_instance_id=instances[0].id,
                    ),
                    BacktestRun(
                        user_id=owner.id,
                        status="failed",
                        strategy_instance_id=instances[0].id,
                    ),
                ]
            )
            session.add_all(
                [
                    BrokerAccount(
                        user_id=owner.id,
                        server="Aron-Demo",
                        login_masked="****1234",
                        status="connected",
                    ),
                    BrokerAccount(
                        user_id=owner.id,
                        server="Aron-Demo",
                        login_masked="****5678",
                        status="error",
                    ),
                ]
            )
            await session.commit()
            return str(admin.id)
    finally:
        await engine.dispose()


def read_health(
    url: str,
    tmp_path: Path,
    redis: FakeRedis,
) -> Any:
    async def load() -> Any:
        engine = create_async_engine(url, poolclass=NullPool)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with factory() as session:
                return await platform_health(
                    session,
                    settings(url, tmp_path),
                    cast(Redis, redis),
                    now=NOW,
                )
        finally:
            await engine.dispose()

    return asyncio.run(load())


def test_platform_health_reports_metrics_and_failing_components(tmp_path: Path) -> None:
    url = database_url()
    upgrade(url)
    seed_health_files(tmp_path)
    asyncio.run(cleanup(url))
    try:
        base = read_health(url, tmp_path, FakeRedis())
        asyncio.run(seed(url))
        health = read_health(url, tmp_path, FakeRedis())

        assert health.generated_at == NOW
        assert health.metrics.active_users == base.metrics.active_users + 2
        assert health.metrics.active_instances == base.metrics.active_instances + 2
        assert health.metrics.paper_running == base.metrics.paper_running + 1
        assert health.metrics.running_backtests == base.metrics.running_backtests + 2
        assert health.metrics.queue_depth == 4
        assert health.metrics.backtest_failure_rate is not None
        assert 0 <= health.metrics.backtest_failure_rate <= 1
        assert health.metrics.terminals.total == base.metrics.terminals.total + 2
        assert health.metrics.terminals.connected == base.metrics.terminals.connected + 1
        assert health.metrics.terminals.error == base.metrics.terminals.error + 1
        statuses = {component.name: component.status for component in health.components}
        assert statuses["database"] == "ok"
        assert statuses["redis"] == "ok"
        assert statuses["worker"] == "ok"
        assert statuses["market_data"] == "degraded"
        if health.metrics.terminals.error:
            assert statuses["terminals"] == "degraded"
        feeds = next(item for item in health.components if item.name == "market_data")
        assert feeds.detail == "1 of 2 feeds failed"
        assert all(component.checked_at == NOW for component in health.components)
    finally:
        asyncio.run(cleanup(url))


def test_stale_or_missing_worker_is_down(tmp_path: Path) -> None:
    url = database_url()
    upgrade(url)
    seed_health_files(tmp_path)
    asyncio.run(cleanup(url))
    try:
        asyncio.run(seed(url))
        stale = read_health(url, tmp_path, FakeRedis(heartbeat=NOW - timedelta(minutes=5)))
        missing = read_health(url, tmp_path, FakeRedis(heartbeat=None))
        redis_down = read_health(url, tmp_path, FakeRedis(fail=True))

        def component(health: Any, name: str) -> Any:
            return next(item for item in health.components if item.name == name)

        assert component(stale, "worker").status == "down"
        assert "stale" in component(stale, "worker").detail
        assert component(missing, "worker").detail == "no heartbeat"
        assert component(redis_down, "redis").status == "down"
        assert redis_down.metrics.queue_depth is None
        assert component(redis_down, "worker").status == "down"
    finally:
        asyncio.run(cleanup(url))


def test_admin_health_endpoint_returns_timestamps(tmp_path: Path) -> None:
    url = database_url()
    upgrade(url)
    seed_health_files(tmp_path)
    asyncio.run(cleanup(url))
    try:
        admin_id = asyncio.run(seed(url))
        token = create_access_token(admin_id, JWT_SECRET)

        with TestClient(create_app(settings(url, tmp_path))) as client:
            client.app.state.redis = FakeRedis()  # type: ignore[attr-defined]
            response = client.get(
                "/api/v1/admin/health",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response.status_code == 200
            body = response.json()
            assert body["generated_at"]
            assert len(body["components"]) == 5
            assert body["metrics"]["terminals"]["total"] >= 2
    finally:
        asyncio.run(cleanup(url))
