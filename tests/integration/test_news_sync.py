"""News sync idempotency, revisions, health and recovery."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime, timedelta

import pytest
from alembic import command
from alembic.config import Config
from smart_news import NewsEvent, NewsProviderError
from smart_worker.jobs.news_sync import DatabaseNewsRepository, NewsSyncJob
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

NOW = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)


def event(title: str = "CPI", actual: str | None = None) -> NewsEvent:
    return NewsEvent(
        event_id=f"id-{title.lower()}",
        time_utc=NOW,
        currency="USD",
        impact="high",
        title=title,
        forecast="2.0%",
        previous="1.9%",
        actual=actual,
    )


class FakeProvider:
    def __init__(self, *results: tuple[NewsEvent, ...] | Exception) -> None:
        self.results = list(results)
        self.calls = 0

    async def load(self) -> tuple[NewsEvent, ...]:
        self.calls += 1
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


def database_url() -> str:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    return url


def config(url: str) -> Config:
    value = Config("alembic.ini")
    value.set_main_option("sqlalchemy.url", url)
    return value


async def clear(url: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            await connection.execute(text("DELETE FROM news_events"))
            await connection.execute(text("DELETE FROM news_sync_state"))
    finally:
        await engine.dispose()


async def revisions(url: str) -> dict[str, int]:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            rows = await connection.execute(text("SELECT title, revision FROM news_events"))
            return {row[0]: row[1] for row in rows}
    finally:
        await engine.dispose()


def test_sync_is_idempotent_revises_changes_and_health_recovers() -> None:
    url = database_url()
    command.upgrade(config(url), "head")
    asyncio.run(clear(url))
    repository = DatabaseNewsRepository(url)
    now = [NOW]
    provider = FakeProvider(
        (event("CPI"), event("NFP")),
        (event("CPI"), event("NFP")),
        (event("CPI", actual="2.4%"), event("NFP")),
    )
    job = NewsSyncJob(provider, repository, clock=lambda: now[0])

    try:
        first = asyncio.run(job.run())
        assert (first.status, first.inserted, first.updated, first.unchanged) == (
            "healthy",
            2,
            0,
            0,
        )

        second = asyncio.run(job.run())
        assert (second.inserted, second.updated, second.unchanged) == (0, 0, 2)

        third = asyncio.run(job.run())
        assert (third.inserted, third.updated, third.unchanged) == (0, 1, 1)
        assert asyncio.run(revisions(url)) == {"CPI": 2, "NFP": 1}

        now[0] += timedelta(hours=3)
        assert job.health()["status"] == "stale"

        failing = FakeProvider(NewsProviderError("feed down"))
        failed = asyncio.run(NewsSyncJob(failing, repository, clock=lambda: now[0]).run())
        assert failed.status == "degraded"
        assert failed.error == "feed down"
        assert failed.event_count == 2
        degraded = NewsSyncJob(failing, repository, clock=lambda: now[0]).health()
        assert degraded["status"] == "degraded"
        assert degraded["last_error"] == "feed down"

        recovered = asyncio.run(
            NewsSyncJob(FakeProvider((event("CPI"),)), repository, clock=lambda: now[0]).run()
        )
        assert recovered.status == "healthy"
    finally:
        repository.close()
        asyncio.run(clear(url))
