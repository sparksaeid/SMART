"""Golden strategy execution, artifact reconciliation and the arq task."""

from __future__ import annotations

import asyncio
import json
import os
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pyarrow.parquet as pq
import pytest
from alembic import command
from alembic.config import Config
from pydantic_settings import SettingsConfigDict
from smart_api.models.backtest import BacktestRun
from smart_api.models.user import User
from smart_core.config import Settings
from smart_marketdata.store import ParquetCandleStore
from smart_marketdata.types import Candle as MarketCandle
from smart_marketdata.types import Timeframe as MarketTimeframe
from smart_strategy_sdk import load_strategy
from smart_worker.artifacts import read_equity, read_trades
from smart_worker.jobs.backtest import BacktestCanceled
from smart_worker.jobs.executor import StrategyExecutor, WorkerSnapshot
from smart_worker.jobs.repository import DatabaseBacktestRepository, sync_database_url
from smart_worker.main import backtest_task
from sqlalchemy import create_engine, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
SMART_DIR = ROOT / "packages/strategies/smart/v1_0_0"
TELEGRAM_ID = 8101
NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
DATA_VERSION = "sha256:" + "c" * 64


class IntegrationSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


class FakeRedis:
    async def exists(self, key: str) -> int:
        del key
        return 0

    async def aclose(self) -> None:
        return None


class FakePublisher:
    def __init__(self) -> None:
        self.messages: list[dict[str, Any]] = []

    def publish(self, run_id: UUID, message: dict[str, Any]) -> None:
        del run_id
        self.messages.append(message)


def golden_candles() -> list[MarketCandle]:
    table = pq.read_table(SMART_DIR / "golden" / "candles.parquet")
    return [
        MarketCandle(
            symbol=row["symbol"],
            timeframe=MarketTimeframe(row["timeframe"]),
            open_time=datetime.fromisoformat(row["open_time"]),
            open=Decimal(row["open"]),
            high=Decimal(row["high"]),
            low=Decimal(row["low"]),
            close=Decimal(row["close"]),
            tick_volume=int(row["tick_volume"]),
            spread=Decimal(row["spread"]),
        )
        for row in table.to_pylist()
    ]


def smart_snapshot(candles: list[MarketCandle]) -> dict[str, Any]:
    loaded = load_strategy(SMART_DIR)
    params = loaded.strategy.Params().model_dump(mode="json")
    return {
        "strategy": {"strategy_key": "smart", "version": "1.0.0", "params": params},
        "symbols": ["EURUSD"],
        "timeframe": "M15",
        "start": candles[0].open_time.isoformat(),
        "end": candles[-1].close_time.isoformat(),
        "initial_balance": "1000",
    }


def test_executor_reproduces_the_golden_run(tmp_path: Path) -> None:
    candles = golden_candles()
    store = ParquetCandleStore(tmp_path / "candles", broker="paper")
    store.write("EURUSD", MarketTimeframe.M15, candles)
    loaded = load_strategy(SMART_DIR)
    snapshot = WorkerSnapshot.model_validate(smart_snapshot(candles))
    progress: list[tuple[int, datetime | None, Decimal | None]] = []
    executor = StrategyExecutor(
        run_id=uuid4(),
        snapshot=snapshot,
        expected_hash=loaded.manifest.content_hash,
        data_version=DATA_VERSION,
        strategies_root=ROOT / "packages/strategies",
        candles_root=tmp_path / "candles",
        artifacts_root=tmp_path / "artifacts",
    )

    def collect(p: int, at: datetime | None, equity: Decimal | None) -> None:
        progress.append((p, at, equity))

    outcome = executor.run(snapshot.model_dump(), collect)

    expected = json.loads((SMART_DIR / "golden" / "trades.json").read_text(encoding="utf-8"))
    assert outcome.summary["trade_count"] == len(expected["trades"]) == 15
    assert outcome.summary["final_balance"] == expected["final_balance"]
    assert Decimal(outcome.summary["final_equity"]) == Decimal("1033.77008").quantize(
        Decimal("0.0001")
    )
    assert outcome.data_version == DATA_VERSION
    assert progress[-1][0] == 99
    assert progress[-1][1] is not None
    assert progress[-1][2] is not None
    assert progress[-1][2].quantize(Decimal("0.00001")) == Decimal(expected["final_equity"])

    trades = read_trades(tmp_path / "artifacts" / outcome.artifacts["trades"].path)
    assert [trade.side.value for trade in trades] == [item["side"] for item in expected["trades"]]
    assert [trade.pnl for trade in trades] == [Decimal(item["pnl"]) for item in expected["trades"]]
    assert [trade.entry_price for trade in trades] == [
        Decimal(item["entry_price"]) for item in expected["trades"]
    ]
    assert [trade.exit_price for trade in trades] == [
        Decimal(item["exit_price"]) for item in expected["trades"]
    ]
    equity = read_equity(tmp_path / "artifacts" / outcome.artifacts["equity"].path)
    assert len(equity) == 600
    assert equity[-1].equity.quantize(Decimal("0.00001")) == Decimal(expected["final_equity"])
    assert outcome.artifacts["summary"].size_bytes > 0


def test_executor_stops_when_canceled(tmp_path: Path) -> None:
    candles = golden_candles()
    ParquetCandleStore(tmp_path / "candles", broker="paper").write(
        "EURUSD", MarketTimeframe.M15, candles
    )
    loaded = load_strategy(SMART_DIR)
    calls = {"count": 0}

    def cancel() -> bool:
        calls["count"] += 1
        return calls["count"] > 1

    executor = StrategyExecutor(
        run_id=uuid4(),
        snapshot=WorkerSnapshot.model_validate(smart_snapshot(candles)),
        expected_hash=loaded.manifest.content_hash,
        data_version=None,
        strategies_root=ROOT / "packages/strategies",
        candles_root=tmp_path / "candles",
        artifacts_root=tmp_path / "artifacts",
        cancel=cancel,
    )

    def ignore(p: int, at: datetime | None, equity: Decimal | None) -> None:
        del p, at, equity

    with pytest.raises(BacktestCanceled):
        executor.run({}, ignore)

    assert calls["count"] == 2


def data_url() -> str:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    return url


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


async def seed_run(url: str, snapshot: dict[str, Any]) -> UUID:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            await _ensure_strategy(session)
            user = await session.scalar(select(User).where(User.telegram_id == TELEGRAM_ID))
            if user is None:
                user = User(telegram_id=TELEGRAM_ID, username="executor", language="en")
                session.add(user)
                await session.flush()
            run = BacktestRun(
                user_id=user.id,
                request_snapshot=snapshot,
                data_version=DATA_VERSION,
                status="queued",
            )
            session.add(run)
            await session.commit()
            return run.id
    finally:
        await engine.dispose()


async def _ensure_strategy(session: Any) -> None:
    from smart_api.models.strategy import Strategy, StrategyVersion

    loaded = load_strategy(SMART_DIR)
    strategy = await session.scalar(select(Strategy).where(Strategy.key == "smart"))
    if strategy is None:
        strategy = Strategy(key="smart", name="Smart")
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
            params_schema={"type": "object"},
            defaults=loaded.strategy.Params().model_dump(mode="json"),
            min_engine_version="1.0.0",
            content_hash=loaded.manifest.content_hash,
            status="published",
            published_at=NOW,
        )
        session.add(version)
        await session.flush()


def test_arq_task_runs_finalizes_and_publishes(tmp_path: Path) -> None:
    url = data_url()
    upgrade(url)
    asyncio.run(delete_user(url))
    candles = golden_candles()
    ParquetCandleStore(tmp_path / "candles", broker="paper").write(
        "EURUSD", MarketTimeframe.M15, candles
    )
    snapshot = smart_snapshot(candles)
    run_id = asyncio.run(seed_run(url, snapshot))
    publisher = FakePublisher()
    repository = DatabaseBacktestRepository(
        url,
        artifacts_root=tmp_path / "artifacts",
        publisher=publisher,
    )
    settings = IntegrationSettings.model_validate(
        {
            "app_env": "dev",
            "database_url": url,
            "jwt_secret": "s" * 32,
            "telegram_bot_token": "123456:test-token",
            "data_dir": str(tmp_path),
            "strategies_dir": str(ROOT / "packages/strategies"),
        }
    )
    context = {"repository": repository, "settings": settings, "redis": FakeRedis()}

    try:
        result = asyncio.run(backtest_task(context, str(run_id), {}))
        assert result["status"] == "done"
        stored = repository.load_run(run_id)
        assert stored is not None and stored.status == "done"
        summary = _stored_summary(url, run_id)
        assert summary["trade_count"] == 15
        assert summary["symbol"] == "EURUSD"
        assert _artifact_count(url, run_id) == 2
        assert [message["status"] for message in publisher.messages][-1] == "done"
        assert any(message["status"] == "running" for message in publisher.messages)
    finally:
        repository.close()
        asyncio.run(delete_user(url))


def _stored_summary(url: str, run_id: UUID) -> dict[str, Any]:
    with create_engine(sync_database_url(url)).connect() as connection:
        summary = connection.execute(
            text("SELECT summary FROM backtest_runs WHERE id = :id"),
            {"id": run_id},
        ).scalar_one()
    return dict(summary)


def _artifact_count(url: str, run_id: UUID) -> int:
    with create_engine(sync_database_url(url)).connect() as connection:
        return int(
            connection.execute(
                text("SELECT count(*) FROM backtest_artifacts WHERE run_id = :id"),
                {"id": run_id},
            ).scalar_one()
        )
