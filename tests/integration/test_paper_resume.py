"""Paper checkpoints survive restarts and the lease allows one runner."""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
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
from smart_worker.paper.runner import PaperRunError, PaperRunner
from smart_worker.paper.state import DatabasePaperStateStore
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

TELEGRAM_ID = 8902
START = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
SYMBOL = "EURUSD"
NOW = datetime(2026, 12, 7, 18, 0, tzinfo=UTC)


class Alternate:
    def on_bar(self, context: Context) -> list[Intent]:
        if context.position is None:
            return [Open(symbol=context.symbol, side=Side.BUY, quantity=Decimal("0.01"))]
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


async def test_three_restarts_resume_without_duplicate_trades() -> None:
    data = quotes()
    checkpoints: list[dict[str, object]] = []
    sessions = []
    batches = [data[0:2], data[2:4], data[4:6], data[6:9]]

    first = runner()
    sessions.append(
        await first.run(feed(batches[0]), on_checkpoint=lambda state: checkpoints.append(state))
    )
    for batch in batches[1:]:
        restarted = runner()
        restarted.restore(checkpoints[-1])
        sessions.append(
            await restarted.run(feed(batch), on_checkpoint=lambda state: checkpoints.append(state))
        )

    orders = [order for session in sessions for order in session.orders]
    assert len(orders) == 8
    assert len({order.order.client_order_id for order in orders}) == 8
    assert all(order.order.status.value == "filled" for order in orders)
    assert sum(len(session.bars) for session in sessions) == 8
    assert sessions[-1].final.balance > Decimal("10000")
    assert sessions[-1].orders[-1].order.side.value == "sell"


async def test_stale_quotes_are_rejected_after_restore() -> None:
    data = quotes()
    first = runner()
    checkpoints: list[dict[str, object]] = []
    await first.run(feed(data[0:2]), on_checkpoint=lambda state: checkpoints.append(state))

    restarted = runner()
    restarted.restore(checkpoints[-1])
    with pytest.raises(PaperRunError, match="older than the checkpoint"):
        await restarted.run(feed([data[0]]))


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


async def seed(url: str) -> UUID:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = User(telegram_id=TELEGRAM_ID, username="resume", language="en")
            strategy = Strategy(
                key=f"paper_resume_{uuid4().hex[:8]}",
                name="Paper Resume",
                description="Resume model.",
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
                name="Paper Resume EURUSD",
                params={},
                symbols=[SYMBOL],
                timeframe="M15",
            )
            session.add(instance)
            await session.commit()
            return instance.id
    finally:
        await engine.dispose()


def test_lease_and_checkpoint_round_trip() -> None:
    url = database_url()
    command.upgrade(config(url), "head")
    asyncio.run(delete_user(url))
    instance_id = asyncio.run(seed(url))
    store = DatabasePaperStateStore(url)
    try:
        assert store.acquire(instance_id, "runner-a", 60, now=NOW) is True
        assert store.acquire(instance_id, "runner-b", 60, now=NOW + timedelta(seconds=10)) is False
        assert store.renew(instance_id, "runner-a", 60, now=NOW + timedelta(seconds=30)) is True
        assert store.renew(instance_id, "runner-b", 60, now=NOW) is False

        state: dict[str, Any] = {"version": 1, "bars": [{"open_time": START.isoformat()}]}
        assert store.save(instance_id, state, "runner-a") is True
        assert store.load(instance_id) == state
        assert store.save(instance_id, state, "runner-b") is False

        assert store.acquire(instance_id, "runner-b", 60, now=NOW + timedelta(seconds=91)) is True
        store.release(instance_id, "runner-b")
        assert store.acquire(instance_id, "runner-c", 60, now=NOW) is True
    finally:
        store.close()
        asyncio.run(delete_user(url))


def test_lease_migration_round_trip() -> None:
    url = database_url()
    cfg = config(url)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "c1a7f3d92e40")
    command.upgrade(cfg, "head")

    async def columns() -> set[str]:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.connect() as connection:
                rows = await connection.execute(
                    text(
                        "SELECT column_name FROM information_schema.columns "
                        "WHERE table_name = 'strategy_instances'"
                    )
                )
                return {row[0] for row in rows}
        finally:
            await engine.dispose()

    assert {"paper_lease_owner", "paper_lease_until"} <= asyncio.run(columns())
