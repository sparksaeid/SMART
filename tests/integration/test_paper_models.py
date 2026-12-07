"""Paper instance columns, event log, equity points and cascade."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from smart_api.models.paper import PaperEquityPoint, PaperEvent
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

TELEGRAM_ID = 8901
NOW = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)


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
            user = User(telegram_id=TELEGRAM_ID, username="paper", language="en")
            strategy = Strategy(
                key=f"paper_{uuid4().hex[:8]}",
                name="Paper Test",
                description="Paper model.",
            )
            session.add_all([user, strategy])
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
                content_hash="sha256:" + "d" * 64,
            )
            session.add(version)
            await session.flush()
            instance = StrategyInstance(
                user_id=user.id,
                strategy_version_id=version.id,
                name="Paper EURUSD",
                params={},
                symbols=["EURUSD"],
                timeframe="M15",
            )
            session.add(instance)
            await session.flush()
            session.add_all(
                [
                    PaperEvent(
                        user_id=user.id,
                        instance_id=instance.id,
                        type="started",
                        payload={"balance": "10000"},
                    ),
                    PaperEquityPoint(
                        user_id=user.id,
                        instance_id=instance.id,
                        recorded_at=NOW,
                        balance=Decimal("10000"),
                        equity=Decimal("9999.5"),
                    ),
                ]
            )
            await session.commit()
            return user.id, instance.id
    finally:
        await engine.dispose()


async def inspect(url: str, instance_id: UUID) -> tuple[str, str, Decimal, int, int]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            instance = await session.get(StrategyInstance, instance_id)
            events = await session.scalar(
                select(func.count())
                .select_from(PaperEvent)
                .where(PaperEvent.instance_id == instance_id)
            )
            points = await session.scalar(
                select(func.count())
                .select_from(PaperEquityPoint)
                .where(PaperEquityPoint.instance_id == instance_id)
            )
            if instance is None:
                return "missing", "missing", Decimal("0"), int(events or 0), int(points or 0)
            return (
                instance.mode,
                instance.paper_status,
                instance.virtual_balance,
                int(events or 0),
                int(points or 0),
            )
    finally:
        await engine.dispose()


def test_paper_defaults_events_and_equity_round_trip() -> None:
    url = database_url()
    command.upgrade(config(url), "head")
    asyncio.run(delete_user(url))
    _user_id, instance_id = asyncio.run(seed(url))

    try:
        assert asyncio.run(inspect(url, instance_id)) == (
            "paper",
            "stopped",
            Decimal("10000.00000000"),
            1,
            1,
        )
    finally:
        asyncio.run(delete_user(url))


def test_constraints_and_instance_cascade() -> None:
    url = database_url()
    command.upgrade(config(url), "head")
    asyncio.run(delete_user(url))
    user_id, instance_id = asyncio.run(seed(url))

    async def violations() -> None:
        engine = create_async_engine(url, poolclass=NullPool)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with factory() as session:
                session.add(
                    PaperEvent(
                        user_id=user_id,
                        instance_id=instance_id,
                        type="bogus",
                    )
                )
                with pytest.raises(IntegrityError):
                    await session.commit()
            async with factory() as session:
                session.add(
                    PaperEquityPoint(
                        user_id=user_id,
                        instance_id=instance_id,
                        recorded_at=NOW,
                        balance=Decimal("-1"),
                        equity=Decimal("0"),
                    )
                )
                with pytest.raises(IntegrityError):
                    await session.commit()
        finally:
            await engine.dispose()

    async def remove_instance() -> None:
        engine = create_async_engine(url, poolclass=NullPool)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with factory() as session:
                instance = await session.get(StrategyInstance, instance_id)
                assert instance is not None
                await session.delete(instance)
                await session.commit()
        finally:
            await engine.dispose()

    try:
        asyncio.run(violations())
        asyncio.run(remove_instance())
        assert asyncio.run(inspect(url, instance_id)) == (
            "missing",
            "missing",
            Decimal("0"),
            0,
            0,
        )
    finally:
        asyncio.run(delete_user(url))


def test_migration_upgrade_and_downgrade() -> None:
    url = database_url()
    cfg = config(url)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "b7e2c4d91a20")
    command.upgrade(cfg, "head")

    async def exists() -> bool:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.connect() as connection:
                for table in ("paper_events", "paper_equity_points"):
                    result = await connection.execute(
                        text("SELECT to_regclass(:name)"),
                        {"name": f"public.{table}"},
                    )
                    if result.scalar_one() is None:
                        return False
                columns = await connection.execute(
                    text(
                        "SELECT column_name FROM information_schema.columns "
                        "WHERE table_name = 'strategy_instances'"
                    )
                )
                names = {row[0] for row in columns}
                return {
                    "mode",
                    "paper_status",
                    "virtual_balance",
                    "paper_started_at",
                    "paper_state",
                } <= names
        finally:
            await engine.dispose()

    assert asyncio.run(exists()) is True
