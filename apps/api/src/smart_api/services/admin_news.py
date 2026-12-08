"""Admin news health, manual sync and CSV import."""

from __future__ import annotations

import asyncio
import csv
import hashlib
import io
from datetime import UTC, datetime
from typing import cast

from smart_news import NewsEvent, NewsProvider
from smart_news.normalize import Impact
from smart_worker.jobs.news_sync import (
    STALE_AFTER,
    DatabaseNewsRepository,
    NewsSyncJob,
    NewsSyncResult,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.models.news import NewsEventRecord, NewsSyncState
from smart_api.schemas.admin_news import AdminNewsHealthResponse, NewsImportResponse

PROVIDER_NAME = "forex_factory"
IMPACTS = {"low", "medium", "high"}


class NewsImportError(ValueError):
    """The CSV file is missing required columns or values."""


async def admin_health(session: AsyncSession) -> AdminNewsHealthResponse:
    state = (
        await session.execute(select(NewsSyncState).where(NewsSyncState.id == 1))
    ).scalar_one_or_none()
    count = await session.scalar(select(func.count()).select_from(NewsEventRecord))
    now = datetime.now(UTC)
    status = "degraded"
    if state is not None and state.last_success_at is not None:
        status = "healthy"
        if state.last_error and (
            state.last_attempt_at is None or state.last_attempt_at > state.last_success_at
        ):
            status = "degraded"
        elif now - state.last_success_at > STALE_AFTER:
            status = "stale"
    return AdminNewsHealthResponse(
        status=status,
        provider=PROVIDER_NAME,
        event_count=int(count or 0),
        last_attempt_at=state.last_attempt_at if state else None,
        last_success_at=state.last_success_at if state else None,
        last_error=state.last_error if state else None,
        stale_after_minutes=int(STALE_AFTER.total_seconds() // 60),
    )


async def run_sync(provider: NewsProvider, database_url: str) -> NewsSyncResult:
    def run() -> NewsSyncResult:
        repository = DatabaseNewsRepository(database_url)
        return asyncio.run(NewsSyncJob(provider, repository).run())

    return await asyncio.to_thread(run)


async def import_csv(
    database_url: str,
    text: str,
    *,
    now: datetime | None = None,
) -> NewsImportResponse:
    events = parse_csv(text)
    moment = now or datetime.now(UTC)

    def run() -> tuple[int, int, int]:
        repository = DatabaseNewsRepository(database_url)
        return repository.upsert(events, moment)

    inserted, updated, unchanged = await asyncio.to_thread(run)
    return NewsImportResponse(
        inserted=inserted,
        updated=updated,
        unchanged=unchanged,
        rows=len(events),
    )


def parse_csv(text: str) -> tuple[NewsEvent, ...]:
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise NewsImportError("CSV header is required")
    normalized = {name.strip().lower(): name for name in reader.fieldnames}
    required = {"time", "currency", "impact", "title"}
    if not required.issubset(normalized):
        raise NewsImportError(f"CSV missing columns: {sorted(required - set(normalized))}")
    events: dict[str, NewsEvent] = {}
    for line, row in enumerate(reader, start=2):
        values = {key: (row.get(original) or "").strip() for key, original in normalized.items()}
        try:
            moment = datetime.fromisoformat(values["time"].replace("Z", "+00:00"))
        except ValueError as exc:
            raise NewsImportError(f"line {line}: invalid time") from exc
        if moment.tzinfo is None:
            raise NewsImportError(f"line {line}: time must be timezone-aware")
        moment = moment.astimezone(UTC)
        currency = values["currency"].upper()
        if len(currency) != 3 or not currency.isalpha():
            raise NewsImportError(f"line {line}: currency must be 3 letters")
        impact = values["impact"].lower()
        if impact not in IMPACTS:
            raise NewsImportError(f"line {line}: impact must be low/medium/high")
        title = values["title"]
        if not title:
            raise NewsImportError(f"line {line}: title is required")
        event_id = hashlib.sha256(f"{currency}|{moment.isoformat()}|{title}".encode()).hexdigest()[
            :16
        ]
        events[event_id] = NewsEvent(
            event_id=event_id,
            time_utc=moment,
            currency=currency,
            impact=cast(Impact, impact),
            title=title,
            forecast=_optional(values.get("forecast")),
            previous=_optional(values.get("previous")),
            actual=_optional(values.get("actual")),
        )
    if not events:
        raise NewsImportError("CSV contains no events")
    return tuple(events.values())


def _optional(value: str | None) -> str | None:
    cleaned = (value or "").strip()
    return cleaned or None
