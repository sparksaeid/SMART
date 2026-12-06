"""Backtest repository lifecycle, artifact verification and progress fan-out."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from smart_engine.metrics import EquityPoint, Trade
from smart_engine.types import Side
from smart_worker.artifacts import ArtifactError, ArtifactWriter
from smart_worker.jobs.repository import (
    DatabaseBacktestRepository,
    JobNotRunnable,
    sync_database_url,
)
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

TELEGRAM_ID = 8001
NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)


class FakePublisher:
    def __init__(self) -> None:
        self.messages: dict[UUID, list[dict[str, Any]]] = {}

    def publish(self, run_id: UUID, message: dict[str, Any]) -> None:
        self.messages.setdefault(run_id, []).append(message)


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


async def seed(url: str, count: int = 1) -> list[UUID]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            from smart_api.models.backtest import BacktestRun
            from smart_api.models.user import User

            user = User(telegram_id=TELEGRAM_ID, username="worker", language="en")
            session.add(user)
            await session.flush()
            runs = [
                BacktestRun(
                    user_id=user.id,
                    request_snapshot={"initial_balance": "1000"},
                    status="queued",
                )
                for _ in range(count)
            ]
            session.add_all(runs)
            await session.commit()
            return [run.id for run in runs]
    finally:
        await engine.dispose()


def data_url() -> str:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    return url


def upgrade(url: str) -> None:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")


def artifacts(run_id: UUID, root: Path) -> dict[str, Any]:
    equity = [
        EquityPoint(NOW, Decimal("1000")),
        EquityPoint(NOW + timedelta(hours=1), Decimal("1010")),
    ]
    trades = [Trade(Side.BUY, NOW, NOW + timedelta(minutes=30), Decimal("10"), Decimal("1"))]
    return ArtifactWriter(root, run_id, now=lambda: NOW).write(equity, trades, {"net": "10"})


def test_repository_lifecycle_persists_progress_and_artifacts(tmp_path: Path) -> None:
    url = data_url()
    upgrade(url)
    asyncio.run(delete_user(url))
    run_id = asyncio.run(seed(url))[0]
    root = tmp_path / "artifacts"
    publisher = FakePublisher()
    repository = DatabaseBacktestRepository(url, artifacts_root=root, publisher=publisher)
    read_url = sync_database_url(url)

    try:
        loaded = repository.load_run(run_id)
        assert loaded is not None
        assert loaded.status == "queued"
        assert loaded.snapshot == {"initial_balance": "1000"}

        assert repository.mark_running(run_id) is True
        assert repository.mark_running(run_id) is False
        repository.update_progress(run_id, 10, NOW, Decimal("1002.5"))
        repository.update_progress(run_id, 5, NOW + timedelta(minutes=1))
        repository.update_progress(run_id, 40, None)

        files = artifacts(run_id, root)
        repository.finalize(run_id, {"net": "10"}, files, "sha256:" + "b" * 64)

        with create_engine(read_url).connect() as connection:
            run = (
                connection.execute(
                    text(
                        "SELECT status, progress, summary, data_version, simulated_at "
                        "FROM backtest_runs WHERE id = :id"
                    ),
                    {"id": run_id},
                )
                .mappings()
                .one()
            )
            artifact_rows = (
                connection.execute(
                    text("SELECT kind FROM backtest_artifacts WHERE run_id = :id"),
                    {"id": run_id},
                )
                .scalars()
                .all()
            )
        assert run["status"] == "done"
        assert run["progress"] == 100
        assert run["summary"] == {"net": "10"}
        assert run["data_version"] == "sha256:" + "b" * 64
        assert run["simulated_at"] is not None
        assert sorted(artifact_rows) == ["equity", "trades"]

        messages = publisher.messages[run_id]
        assert messages[0]["status"] == "running"
        assert messages[0]["progress"] == 10
        assert messages[0]["equity"] == "1002.5"
        assert messages[-1]["status"] == "done"

        with pytest.raises(JobNotRunnable):
            repository.finalize(run_id, {"net": "10"}, files, None)
    finally:
        repository.close()
        asyncio.run(delete_user(url))


def test_tampered_artifact_never_marks_done(tmp_path: Path) -> None:
    url = data_url()
    upgrade(url)
    asyncio.run(delete_user(url))
    run_id = asyncio.run(seed(url))[0]
    root = tmp_path / "artifacts"
    repository = DatabaseBacktestRepository(url, artifacts_root=root)
    read_url = sync_database_url(url)
    try:
        repository.mark_running(run_id)
        files = artifacts(run_id, root)
        path = root / files["trades"].path
        path.write_bytes(path.read_bytes() + b"tampered")

        with pytest.raises(ArtifactError, match="changed"):
            repository.finalize(run_id, {}, files, None)

        with create_engine(read_url).connect() as connection:
            status = connection.execute(
                text("SELECT status FROM backtest_runs WHERE id = :id"),
                {"id": run_id},
            ).scalar_one()
        assert status == "running"
        repository.mark_failed(run_id, "artifact failed")
    finally:
        repository.close()
        asyncio.run(delete_user(url))


def test_failed_and_canceled_are_terminal_and_published_once(tmp_path: Path) -> None:
    url = data_url()
    upgrade(url)
    asyncio.run(delete_user(url))
    failed_id, canceled_id = asyncio.run(seed(url, count=2))
    publisher = FakePublisher()
    repository = DatabaseBacktestRepository(
        url, artifacts_root=tmp_path / "artifacts", publisher=publisher
    )
    try:
        repository.mark_failed(failed_id, "boom")
        repository.mark_failed(failed_id, "boom again")
        repository.mark_canceled(canceled_id)
        repository.mark_canceled(canceled_id)

        with create_engine(sync_database_url(url)).connect() as connection:
            statuses: dict[UUID, str] = dict(
                connection.execute(
                    text("SELECT id, status FROM backtest_runs WHERE id IN (:a, :b)"),
                    {"a": failed_id, "b": canceled_id},
                ).all()
            )
        assert statuses[failed_id] == "failed"
        assert statuses[canceled_id] == "canceled"
        assert [message["status"] for message in publisher.messages[failed_id]] == ["failed"]
        assert [message["status"] for message in publisher.messages[canceled_id]] == ["canceled"]
    finally:
        repository.close()
        asyncio.run(delete_user(url))
