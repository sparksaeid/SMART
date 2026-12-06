"""Backtest tables, idempotency constraints, cascade and migration."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from smart_api.models.backtest import BacktestArtifact, BacktestIdempotency, BacktestRun
from smart_api.models.user import User
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

TELEGRAM_ID = 7501


def database_url() -> str:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    return url


def config(url: str) -> Config:
    value = Config("alembic.ini")
    value.set_main_option("sqlalchemy.url", url)
    return value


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


async def seed(url: str) -> tuple[UUID, UUID]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = User(telegram_id=TELEGRAM_ID, username="backtest", language="en")
            session.add(user)
            await session.flush()
            run = BacktestRun(
                user_id=user.id,
                request_snapshot={"symbols": ["EURUSD"], "timeframe": "M15"},
                cache_key="a" * 64,
                data_version="sha256:" + "a" * 64,
                started_at=datetime(2026, 12, 6, 12, 0, tzinfo=UTC),
            )
            session.add(run)
            await session.flush()
            session.add(
                BacktestArtifact(
                    run_id=run.id,
                    kind="trades",
                    path="backtests/run/trades.json",
                    size_bytes=10,
                    content_hash="sha256:" + "b" * 64,
                )
            )
            session.add(
                BacktestIdempotency(
                    user_id=user.id,
                    idempotency_key="key-1",
                    run_id=run.id,
                )
            )
            await session.commit()
            return user.id, run.id
    finally:
        await engine.dispose()


async def duplicate_idempotency(url: str, user_id: UUID, run_id: UUID) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            session.add(
                BacktestIdempotency(
                    user_id=user_id,
                    idempotency_key="key-1",
                    run_id=run_id,
                )
            )
            with pytest.raises(IntegrityError):
                await session.commit()
            await session.rollback()
    finally:
        await engine.dispose()


async def counts(url: str) -> tuple[int, int, int]:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            runs = await connection.scalar(select(func.count()).select_from(BacktestRun))
            artifacts = await connection.scalar(select(func.count()).select_from(BacktestArtifact))
            keys = await connection.scalar(select(func.count()).select_from(BacktestIdempotency))
            return int(runs or 0), int(artifacts or 0), int(keys or 0)
    finally:
        await engine.dispose()


def test_migration_upgrade_and_downgrade() -> None:
    url = database_url()
    cfg = config(url)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "0b3bcf856279")
    command.upgrade(cfg, "head")
    assert asyncio.run(_backtest_tables(url)) is True


async def _backtest_tables(url: str) -> bool:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            for table in ("backtest_runs", "backtest_artifacts", "backtest_idempotency"):
                result = await connection.execute(
                    text("SELECT to_regclass(:name)"), {"name": f"public.{table}"}
                )
                if result.scalar_one() is None:
                    return False
            return True
    finally:
        await engine.dispose()


def test_constraints_and_cascade() -> None:
    url = database_url()
    command.upgrade(config(url), "head")
    asyncio.run(delete_user(url))
    user_id, run_id = asyncio.run(seed(url))

    asyncio.run(duplicate_idempotency(url, user_id, run_id))
    assert asyncio.run(counts(url)) == (1, 1, 1)

    asyncio.run(delete_user(url))
    assert asyncio.run(counts(url)) == (0, 0, 0)
