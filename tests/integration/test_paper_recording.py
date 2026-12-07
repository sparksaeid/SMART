"""Paper fills and equity persist to the shared tables with source=paper."""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_engine.context import Context
from smart_engine.intents import Close, Intent, Open
from smart_engine.types import Side, SymbolSpec
from smart_marketdata.types import Quote, Timeframe
from smart_worker.paper.recorder import PaperRecorder
from smart_worker.paper.runner import PaperRunner, PaperRunResult
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

TELEGRAM_ID = 8903
START = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
SYMBOL = "EURUSD"
NOW = datetime(2026, 12, 7, 18, 0, tzinfo=UTC)


class Alternate:
    def on_bar(self, context: Context) -> list[Intent]:
        if context.position is None:
            return [Open(symbol=context.symbol, side=Side.BUY, quantity=Decimal("0.10"))]
        return [Close(position_id=context.position.position_id)]


def spec() -> SymbolSpec:
    return SymbolSpec(
        symbol=SYMBOL,
        digits=5,
        point=Decimal("0.00001"),
        contract_size=Decimal("100000"),
        min_lot=Decimal("0.01"),
        max_lot=Decimal("100"),
        lot_step=Decimal("0.01"),
        margin_rate=Decimal("0.01"),
    )


def quotes(count: int = 9) -> list[Quote]:
    items: list[Quote] = []
    price = Decimal("1.10000")
    for index in range(count):
        middle = price + Decimal(index) * Decimal("0.00100")
        items.append(
            Quote(
                symbol=SYMBOL,
                bid=middle - Decimal("0.00010"),
                ask=middle + Decimal("0.00010"),
                time=START + timedelta(minutes=15 * index, seconds=5),
            )
        )
    return items


async def feed(items: Sequence[Quote]) -> AsyncIterator[Quote]:
    for item in items:
        yield item


def runner() -> PaperRunner:
    return PaperRunner(
        symbol=SYMBOL,
        timeframe=Timeframe.M15,
        spec=spec(),
        strategy=Alternate(),
        initial_balance=Decimal("10000"),
    )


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
            user = User(telegram_id=TELEGRAM_ID, username="recorder", language="en")
            strategy = Strategy(
                key=f"paper_record_{uuid4().hex[:8]}",
                name="Paper Record",
                description="Record model.",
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
                content_hash="sha256:" + uuid4().hex * 2,
            )
            session.add(version)
            await session.flush()
            instance = StrategyInstance(
                user_id=user.id,
                strategy_version_id=version.id,
                name="Paper Record EURUSD",
                params={},
                symbols=[SYMBOL],
                timeframe="M15",
            )
            session.add(instance)
            await session.commit()
            return user.id, instance.id
    finally:
        await engine.dispose()


def test_record_reconciles_and_is_idempotent() -> None:
    url = database_url()
    command.upgrade(config(url), "head")
    asyncio.run(delete_user(url))
    user_id, instance_id = asyncio.run(seed(url))
    recorder = PaperRecorder(url)
    data = quotes()
    batches = [data[0:2], data[2:4], data[4:6], data[6:9]]

    async def scenario() -> tuple[Decimal, Decimal, PaperRunResult]:
        first = runner()
        result = await first.run(feed(batches[0]), on_checkpoint=lambda state: None)
        recorder.record(instance_id=instance_id, user_id=user_id, result=result, spec=spec())
        for batch in batches[1:]:
            restarted = runner()
            restarted.restore(first.export_checkpoint())
            result = await restarted.run(feed(batch), on_checkpoint=lambda state: None)
            recorder.record(instance_id=instance_id, user_id=user_id, result=result, spec=spec())
            first = restarted
        return result.final.balance, result.final.equity, result

    try:
        balance, equity, last_result = asyncio.run(scenario())
        trade_count, point_count = recorder.counts(instance_id)
        assert trade_count == 4
        assert point_count == 8
        assert recorder.reconcile(instance_id) == (balance - Decimal("10000")).quantize(
            Decimal("0.00001")
        )

        sources = asyncio.run(sources_for(url, instance_id))
        assert sources == {("trades", "paper"), ("equity_points", "paper")}

        last = asyncio.run(last_equity(url, instance_id))
        assert last == equity

        recorder.record(
            instance_id=instance_id,
            user_id=user_id,
            result=last_result,
            spec=spec(),
        )
        assert recorder.counts(instance_id) == (trade_count, point_count)
    finally:
        recorder.close()
        asyncio.run(delete_user(url))


async def sources_for(url: str, instance_id: UUID) -> set[tuple[str, str]]:
    engine = create_async_engine(url, poolclass=NullPool)
    queries = {
        "trades": text("SELECT DISTINCT source FROM trades WHERE instance_id = :id"),
        "equity_points": text("SELECT DISTINCT source FROM equity_points WHERE instance_id = :id"),
    }
    try:
        async with engine.connect() as connection:
            found: set[tuple[str, str]] = set()
            for table, query in queries.items():
                rows = await connection.execute(query, {"id": instance_id})
                found.update((table, str(row[0])) for row in rows)
            return found
    finally:
        await engine.dispose()


async def last_equity(url: str, instance_id: UUID) -> Decimal:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            value = await connection.execute(
                text(
                    "SELECT equity FROM equity_points WHERE instance_id = :id "
                    "ORDER BY recorded_at DESC LIMIT 1"
                ),
                {"id": instance_id},
            )
            return Decimal(str(value.scalar_one()))
    finally:
        await engine.dispose()
