"""Tenant-aware economic calendar list and sync health."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from smart_news.gate import currencies_for_symbols
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.auth.dependencies import get_current_user
from smart_api.deps import get_session
from smart_api.models.news import NewsEventRecord, NewsSyncState
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.schemas.news import NewsEventResponse, NewsHealthResponse, NewsListResponse

router = APIRouter(prefix="/news", tags=["news"])
STALE_AFTER = timedelta(hours=2)


@router.get("", response_model=NewsListResponse)
async def list_news(
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    from_: Annotated[datetime | None, Query(alias="from")] = None,
    to: datetime | None = None,
    currency: Annotated[str | None, Query(min_length=3, max_length=3)] = None,
    impact: Literal["low", "medium", "high"] | None = None,
    affects_only: bool = False,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
) -> NewsListResponse:
    now = datetime.now(UTC)
    start = from_ or now - timedelta(days=1)
    end = to or now + timedelta(days=7)
    if end <= start:
        end = start + timedelta(days=7)
    symbols = (
        await session.scalars(
            select(StrategyInstance.symbols).where(
                StrategyInstance.user_id == user.id,
                StrategyInstance.mode.in_(("paper", "live")),
                StrategyInstance.status == "active",
            )
        )
    ).all()
    currencies = currencies_for_symbols([symbol for group in symbols for symbol in group])
    statement = select(NewsEventRecord).where(
        NewsEventRecord.time_utc >= start,
        NewsEventRecord.time_utc <= end,
    )
    if currency:
        statement = statement.where(NewsEventRecord.currency == currency.upper())
    if impact:
        statement = statement.where(NewsEventRecord.impact == impact)
    rows = (await session.scalars(statement.order_by(NewsEventRecord.time_utc).limit(limit))).all()
    items = [
        NewsEventResponse(
            id=row.id,
            event_id=row.event_id,
            time_utc=row.time_utc,
            currency=row.currency,
            impact=row.impact,
            title=row.title,
            forecast=row.forecast,
            previous=row.previous,
            actual=row.actual,
            revision=row.revision,
            affects=row.currency in currencies,
        )
        for row in rows
    ]
    if affects_only:
        items = [item for item in items if item.affects]
    return NewsListResponse(items=items)


@router.get("/health", response_model=NewsHealthResponse)
async def news_health(
    _user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> NewsHealthResponse:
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
    return NewsHealthResponse(
        status=status,
        event_count=int(count or 0),
        last_attempt_at=state.last_attempt_at if state else None,
        last_success_at=state.last_success_at if state else None,
        last_error=state.last_error if state else None,
    )
