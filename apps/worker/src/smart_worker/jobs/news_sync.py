"""Periodic, idempotent economic-calendar sync with health reporting."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from smart_news import NewsEvent, NewsProvider, NewsProviderError
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from smart_worker.jobs.repository import sync_database_url

STALE_AFTER = timedelta(hours=2)


@dataclass(frozen=True, slots=True)
class NewsSyncResult:
    status: str
    inserted: int
    updated: int
    unchanged: int
    event_count: int
    last_success_at: datetime | None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "inserted": self.inserted,
            "updated": self.updated,
            "unchanged": self.unchanged,
            "event_count": self.event_count,
            "last_success_at": self.last_success_at.isoformat() if self.last_success_at else None,
            "error": self.error,
        }


class NewsRepository(Protocol):
    def upsert(self, events: Sequence[NewsEvent], fetched_at: datetime) -> tuple[int, int, int]: ...

    def mark(
        self,
        *,
        attempt_at: datetime,
        success_at: datetime | None,
        error: str | None,
        status: str,
    ) -> None: ...

    def state(self) -> dict[str, Any] | None: ...

    def count(self) -> int: ...


class DatabaseNewsRepository:
    def __init__(self, database_url: str, *, engine: Engine | None = None) -> None:
        self._engine = engine or create_engine(sync_database_url(database_url), pool_pre_ping=True)

    def upsert(self, events: Sequence[NewsEvent], fetched_at: datetime) -> tuple[int, int, int]:
        inserted = updated = unchanged = 0
        with self._engine.begin() as connection:
            existing = {
                row["event_id"]: row
                for row in connection.execute(
                    text(
                        "SELECT event_id, time_utc, currency, impact, title, forecast, "
                        "previous, actual FROM news_events"
                    )
                ).mappings()
            }
            for event in events:
                row = existing.get(event.event_id)
                if row is None:
                    connection.execute(
                        text(
                            "INSERT INTO news_events (id, event_id, time_utc, currency, impact, "
                            "title, forecast, previous, actual, revision, source, fetched_at, "
                            "created_at, updated_at) VALUES (:id, :event_id, :time_utc, "
                            ":currency, :impact, :title, :forecast, :previous, :actual, 1, "
                            "'forex_factory', :fetched_at, now(), now())"
                        ),
                        _params(event, fetched_at) | {"id": uuid.uuid4()},
                    )
                    inserted += 1
                    continue
                if _same(row, event):
                    unchanged += 1
                    continue
                connection.execute(
                    text(
                        "UPDATE news_events SET time_utc = :time_utc, currency = :currency, "
                        "impact = :impact, title = :title, forecast = :forecast, "
                        "previous = :previous, actual = :actual, revision = revision + 1, "
                        "fetched_at = :fetched_at, updated_at = now() WHERE event_id = :event_id"
                    ),
                    _params(event, fetched_at) | {"event_id": event.event_id},
                )
                updated += 1
        return inserted, updated, unchanged

    def mark(
        self,
        *,
        attempt_at: datetime,
        success_at: datetime | None,
        error: str | None,
        status: str,
    ) -> None:
        with self._engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO news_sync_state (id, last_attempt_at, last_success_at, "
                    "last_error, status) VALUES (1, :attempt_at, :success_at, :error, :status) "
                    "ON CONFLICT (id) DO UPDATE SET last_attempt_at = excluded.last_attempt_at, "
                    "last_success_at = COALESCE(excluded.last_success_at, "
                    "news_sync_state.last_success_at), last_error = excluded.last_error, "
                    "status = excluded.status"
                ),
                {
                    "attempt_at": attempt_at,
                    "success_at": success_at,
                    "error": error[:512] if error else None,
                    "status": status,
                },
            )

    def state(self) -> dict[str, Any] | None:
        with self._engine.connect() as connection:
            row = (
                connection.execute(
                    text(
                        "SELECT last_attempt_at, last_success_at, last_error, status "
                        "FROM news_sync_state WHERE id = 1"
                    )
                )
                .mappings()
                .first()
            )
        return dict(row) if row is not None else None

    def count(self) -> int:
        with self._engine.connect() as connection:
            return int(connection.execute(text("SELECT COUNT(*) FROM news_events")).scalar_one())

    def close(self) -> None:
        self._engine.dispose()


class NewsSyncJob:
    def __init__(
        self,
        provider: NewsProvider,
        repository: NewsRepository,
        *,
        clock: Callable[[], datetime] | None = None,
        stale_after: timedelta = STALE_AFTER,
    ) -> None:
        self._provider = provider
        self._repository = repository
        self._clock = clock or (lambda: datetime.now(UTC))
        self._stale_after = stale_after

    async def run(self) -> NewsSyncResult:
        now = self._clock()
        try:
            events = await self._provider.load()
        except NewsProviderError as exc:
            self._repository.mark(
                attempt_at=now,
                success_at=None,
                error=str(exc),
                status="degraded",
            )
            state = self._repository.state() or {}
            return NewsSyncResult(
                "degraded",
                0,
                0,
                0,
                self._repository.count(),
                state.get("last_success_at"),
                str(exc),
            )
        inserted, updated, unchanged = await asyncio.to_thread(self._repository.upsert, events, now)
        self._repository.mark(
            attempt_at=now,
            success_at=now,
            error=None,
            status="healthy",
        )
        return NewsSyncResult(
            "healthy",
            inserted,
            updated,
            unchanged,
            self._repository.count(),
            now,
        )

    def health(self) -> dict[str, Any]:
        now = self._clock()
        state = self._repository.state() or {}
        last_success = state.get("last_success_at")
        last_attempt = state.get("last_attempt_at")
        last_error = state.get("last_error")
        status = "healthy"
        if last_success is None or (
            last_error and last_attempt is not None and last_attempt > last_success
        ):
            status = "degraded"
        elif now - last_success > self._stale_after:
            status = "stale"
        return {
            "status": status,
            "event_count": self._repository.count(),
            "last_attempt_at": last_attempt,
            "last_success_at": last_success,
            "last_error": last_error,
        }


def _params(event: NewsEvent, fetched_at: datetime) -> dict[str, Any]:
    return {
        "event_id": event.event_id,
        "time_utc": event.time_utc,
        "currency": event.currency,
        "impact": event.impact,
        "title": event.title,
        "forecast": event.forecast,
        "previous": event.previous,
        "actual": event.actual,
        "fetched_at": fetched_at,
    }


def _same(row: Any, event: NewsEvent) -> bool:
    return bool(
        row["time_utc"] == event.time_utc
        and row["currency"] == event.currency
        and row["impact"] == event.impact
        and row["title"] == event.title
        and row["forecast"] == event.forecast
        and row["previous"] == event.previous
        and row["actual"] == event.actual
    )


async def news_sync_task(context: dict[str, Any]) -> dict[str, Any]:
    job = NewsSyncJob(context["news_provider"], context["news_repository"])
    return (await job.run()).to_dict()
