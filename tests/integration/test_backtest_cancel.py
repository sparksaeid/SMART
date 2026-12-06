"""Backtest idempotent submission, cancellation flags and job cancel."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import pytest
from smart_api.models.backtest import BacktestRun
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.schemas.backtest import BacktestRequest
from smart_api.services.backtest_preflight import build_snapshot
from smart_api.services.backtest_service import cancel_run, create_run, retry_run
from smart_engine.intents import Intent, Nothing
from smart_engine.types import Candle, SymbolSpec, Timeframe
from smart_worker.jobs.backtest import (
    BacktestCanceled,
    BacktestJob,
    EngineExecutor,
    MemoryCancellation,
)
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

TELEGRAM_ID = 7601
NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)


class FakeRedis:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        del ex
        self.values[key] = value


class FakeRepository:
    def __init__(self) -> None:
        self.status = "queued"
        self.progress: list[int] = []
        self.finalized = False

    def mark_running(self, run_id: Any) -> bool:
        del run_id
        self.status = "running"
        return True

    def update_progress(
        self,
        run_id: Any,
        percent: int,
        simulated_at: Any,
        equity: Any = None,
    ) -> None:
        del run_id, simulated_at, equity
        self.progress.append(percent)

    def finalize(self, *args: Any) -> None:
        del args
        self.status = "done"
        self.finalized = True

    def mark_failed(self, run_id: Any, error: str) -> None:
        del run_id, error
        self.status = "failed"

    def mark_canceled(self, run_id: Any) -> None:
        del run_id
        self.status = "canceled"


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


async def seed(url: str) -> tuple[User, Any, str]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            strategy = Strategy(key=f"test_{uuid4().hex[:6]}", name="Test")
            session.add(strategy)
            await session.flush()
            version = StrategyVersion(
                strategy_id=strategy.id,
                version="1.0.0",
                changelog_en="Initial.",
                changelog_fa="اولیه.",
                params_schema={"type": "object"},
                defaults={},
                min_engine_version="1.0.0",
                content_hash="sha256:" + "a" * 64,
                status="published",
                published_at=NOW,
            )
            version.strategy = strategy
            session.add(version)
            user = User(telegram_id=TELEGRAM_ID, username="cancel", language="en")
            session.add(user)
            await session.flush()
            instance = StrategyInstance(
                user_id=user.id,
                strategy_version_id=version.id,
                name="Test 1.0.0",
                params={"lookback": 20},
                symbols=["EURUSD"],
                timeframe="M15",
                status="draft",
            )
            session.add(instance)
            await session.commit()
            await session.refresh(user)
            await session.refresh(version)
            await session.refresh(instance)
            request = BacktestRequest(
                instance_id=instance.id,
                symbols=["EURUSD"],
                timeframe="M15",
                start=NOW,
                end=NOW + timedelta(days=30),
            )
            snapshot = build_snapshot(instance, version, request, now=NOW)
            return user, snapshot, "a" * 64
    finally:
        await engine.dispose()


def data_url() -> str:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    return url


async def _create_twice(
    url: str, user: User, snapshot: Any, cache_key: str
) -> tuple[UUID, UUID, bool, bool, int]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            first, created = await create_run(
                session,
                user,
                snapshot,
                cache_key=cache_key,
                idempotency_key="same-key",
            )
            second, created_again = await create_run(
                session,
                user,
                snapshot,
                cache_key=cache_key,
                idempotency_key="same-key",
            )
            count = await session.scalar(
                select(func.count()).select_from(BacktestRun).where(BacktestRun.user_id == user.id)
            )
            return first.id, second.id, created, created_again, int(count or 0)
    finally:
        await engine.dispose()


async def _fail_and_retry(
    url: str, user: User, snapshot: Any, cache_key: str
) -> tuple[bool, bool, str]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            run, _ = await create_run(session, user, snapshot, cache_key=cache_key)
            stored = await session.get(BacktestRun, run.id)
            assert stored is not None
            stored.status = "failed"
            await session.commit()
            first = await retry_run(session, user, run.id)
            second = await retry_run(session, user, run.id)
            await session.refresh(stored)
            return first, second, stored.status
    finally:
        await engine.dispose()


def test_idempotent_post_returns_the_same_run() -> None:
    url = data_url()
    asyncio.run(delete_user(url))
    user, snapshot, cache_key = asyncio.run(seed(url))
    try:
        first, second, created, created_again, count = asyncio.run(
            _create_twice(url, user, snapshot, cache_key)
        )
        assert first == second
        assert created is True
        assert created_again is False
        assert count == 1
    finally:
        asyncio.run(delete_user(url))


def test_retry_resets_a_failed_run() -> None:
    url = data_url()
    asyncio.run(delete_user(url))
    user, snapshot, cache_key = asyncio.run(seed(url))
    try:
        first, second, status = asyncio.run(_fail_and_retry(url, user, snapshot, cache_key))
        assert first is True
        assert second is False
        assert status == "queued"
    finally:
        asyncio.run(delete_user(url))


def test_cancel_run_sets_the_redis_flag() -> None:
    url = data_url()
    asyncio.run(delete_user(url))
    user, snapshot, cache_key = asyncio.run(seed(url))
    try:

        async def submit_and_cancel() -> tuple[bool, dict[str, str]]:
            engine = create_async_engine(url, poolclass=NullPool)
            factory = async_sessionmaker(engine, expire_on_commit=False)
            try:
                async with factory() as session:
                    run, _ = await create_run(session, user, snapshot, cache_key=cache_key)
                    redis = FakeRedis()
                    canceled = await cancel_run(session, redis, user, run.id)
                    return canceled, redis.values
            finally:
                await engine.dispose()

        canceled, values = asyncio.run(submit_and_cancel())
        assert canceled is True
        assert any(key.startswith("backtest:cancel:") for key in values)
    finally:
        asyncio.run(delete_user(url))


class Noop:
    def on_bar(self, context: Any) -> list[Intent]:
        del context
        return [Nothing()]


def spec() -> SymbolSpec:
    return SymbolSpec(
        symbol="EURUSD",
        digits=5,
        point=Decimal("0.00001"),
        contract_size=Decimal("100000"),
        min_lot=Decimal("0.01"),
        max_lot=Decimal("100"),
        lot_step=Decimal("0.01"),
        margin_rate=Decimal("0.01"),
    )


def candles() -> list[Candle]:
    return [
        Candle(
            symbol="EURUSD",
            timeframe=Timeframe.M15,
            open_time=NOW + timedelta(minutes=15 * index),
            open=Decimal("1.1"),
            high=Decimal("1.1002"),
            low=Decimal("1.0998"),
            close=Decimal("1.1001"),
        )
        for index in range(6)
    ]


def test_engine_executor_stops_within_one_batch() -> None:
    calls = {"count": 0}

    def cancel() -> bool:
        calls["count"] += 1
        return calls["count"] > 1

    repository = FakeRepository()
    executor = EngineExecutor(
        strategy_factory=Noop,
        candles=candles(),
        spec=spec(),
        cancel=cancel,
    )
    with pytest.raises(BacktestCanceled):
        BacktestJob(repository).run(uuid4(), {"initial_balance": "1000"}, executor)

    assert repository.status == "canceled"
    assert repository.finalized is False
    assert repository.progress == [16]


def test_pre_canceled_job_never_runs() -> None:
    run_id = uuid4()
    cancellation = MemoryCancellation()
    cancellation.cancel(run_id)
    repository = FakeRepository()
    with pytest.raises(BacktestCanceled):
        BacktestJob(repository, cancellation).run(
            run_id,
            {},
            EngineExecutor(
                strategy_factory=Noop,
                candles=candles(),
                spec=spec(),
            ),
        )
    assert repository.status == "canceled"
