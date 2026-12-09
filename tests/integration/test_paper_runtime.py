"""Paper runtime: closed candles, checkpoint, equity and flatten on request."""

from __future__ import annotations

import asyncio
import json
import os
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_marketdata.fixture import FixtureProvider
from smart_marketdata.specs import paper_spec
from smart_marketdata.types import Candle, Timeframe
from smart_worker.jobs.repository import sync_database_url
from smart_worker.paper.runtime import PaperRuntime
from sqlalchemy import create_engine, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

USER = 7511
START = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)
ROOT = Path(__file__).resolve().parents[2]


async def clear(url: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM users WHERE telegram_id = :id"), {"id": USER}
            )
    finally:
        await engine.dispose()


async def seed(url: str) -> UUID:
    manifest = json.loads(
        (ROOT / "packages/strategies/smart/v1_0_0/manifest.json").read_text(encoding="utf-8")
    )
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = User(telegram_id=USER, username="paper-runtime", language="en")
            strategy = await session.scalar(select(Strategy).where(Strategy.key == "smart"))
            if strategy is None:
                strategy = Strategy(key="smart", name="Smart", description="Runtime.")
                session.add(strategy)
                await session.flush()
            session.add(user)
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
                    status="published",
                    published_at=START,
                    changelog_en="Initial.",
                    changelog_fa="اولیه.",
                    params_schema={"type": "object", "properties": {}},
                    defaults={},
                    min_engine_version="1.0.0",
                    content_hash=manifest["content_hash"],
                )
                session.add(version)
                await session.flush()
            instance = StrategyInstance(
                user_id=user.id,
                strategy_version_id=version.id,
                name="Runtime EURUSD",
                params={},
                symbols=["EURUSD"],
                timeframe="M1",
                status="active",
                paper_status="running",
                paper_run_since=START,
            )
            session.add(instance)
            await session.commit()
            return instance.id
    finally:
        await engine.dispose()


def candles(count: int = 4) -> list[Candle]:
    spec = paper_spec("EURUSD")
    rows = []
    for index in range(count):
        price = Decimal("1.1000") + Decimal(index) / Decimal("10000")
        rows.append(
            Candle(
                symbol="EURUSD",
                timeframe=Timeframe.M1,
                open_time=START + timedelta(minutes=index),
                open=price,
                high=price + Decimal("0.0002"),
                low=price - Decimal("0.0002"),
                close=price + Decimal("0.0001"),
                tick_volume=10,
                spread=spec.point * 2,
            )
        )
    return rows


def test_runtime_persists_checkpoint_equity_and_flattens() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    asyncio.run(clear(url))
    instance_id = asyncio.run(seed(url))
    now = START + timedelta(minutes=10)
    provider = FixtureProvider(
        candles={("EURUSD", Timeframe.M1): candles()},
        specs={"EURUSD": paper_spec("EURUSD")},
    )
    runtime = PaperRuntime(
        database_url=url,
        strategies_root=ROOT / "packages/strategies",
        provider=provider,
        owner="test-runtime",
    )
    try:
        asyncio.run(runtime.tick(instance_id, now=now))
    finally:
        runtime.close()

    engine = create_engine(sync_database_url(url))
    try:
        with engine.connect() as connection:
            row = (
                connection.execute(
                    text(
                        "SELECT paper_state, paper_status, paper_lease_owner "
                        "FROM strategy_instances WHERE id = :id"
                    ),
                    {"id": instance_id},
                )
                .mappings()
                .one()
            )
            equity = connection.execute(
                text("SELECT count(*) FROM equity_points WHERE instance_id = :id"),
                {"id": instance_id},
            ).scalar_one()
        state = row["paper_state"]
        assert row["paper_status"] == "running"
        assert row["paper_lease_owner"] is None
        assert state["checkpoint"]["bars"]
        assert equity >= 1

        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE strategy_instances SET paper_status = 'paused', "
                    "paper_state = CAST(:state AS jsonb) WHERE id = :id"
                ),
                {
                    "id": instance_id,
                    "state": json.dumps(
                        {
                            **state,
                            "last_price": "1.1005",
                            "emergency_stop": {
                                "mode": "flatten",
                                "flatten_requested": True,
                                "at": now.isoformat(),
                            },
                        }
                    ),
                },
            )
            connection.execute(
                text(
                    "INSERT INTO trades (id, user_id, instance_id, source, ticket, symbol, side, "
                    "volume, open_time, open_price, commission, swap, tags, created_at, "
                    "updated_at) "
                    "SELECT gen_random_uuid(), user_id, id, 'paper', 'open-1', 'EURUSD', 'buy', "
                    "0.10, :open_time, 1.1000, 0, 0, '{}'::jsonb, now(), now() "
                    "FROM strategy_instances WHERE id = :id"
                ),
                {"id": instance_id, "open_time": START},
            )

        runtime = PaperRuntime(
            database_url=url,
            strategies_root=ROOT / "packages/strategies",
            provider=provider,
            owner="test-runtime",
        )
        try:
            asyncio.run(runtime.tick(instance_id, now=now + timedelta(minutes=1)))
        finally:
            runtime.close()

        with engine.connect() as connection:
            row = (
                connection.execute(
                    text(
                        "SELECT paper_status, "
                        "paper_state->'emergency_stop'->>'flatten_requested' AS requested "
                        "FROM strategy_instances WHERE id = :id"
                    ),
                    {"id": instance_id},
                )
                .mappings()
                .one()
            )
            trade = (
                connection.execute(
                    text(
                        "SELECT close_time, close_price FROM trades "
                        "WHERE instance_id = :id AND source = 'paper'"
                    ),
                    {"id": instance_id},
                )
                .mappings()
                .one()
            )
        assert row["paper_status"] == "stopped"
        assert row["requested"] == "false"
        assert trade["close_time"] is not None
        assert Decimal(str(trade["close_price"])) == Decimal("1.1005")
    finally:
        engine.dispose()
