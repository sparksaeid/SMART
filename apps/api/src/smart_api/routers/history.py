"""Tenant-scoped deal history and CSV export."""

from __future__ import annotations

import binascii
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from smart_brokers.types import BrokerDeal, BrokerSide, DealSource
from smart_core.errors import AppError, ErrorCode
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.auth.dependencies import get_current_user
from smart_api.deps import get_history_provider, get_session
from smart_api.models.account import BrokerAccount
from smart_api.models.user import User
from smart_api.schemas.history import HistoryPage
from smart_api.services.history import (
    HistoryProvider,
    export_csv,
    filter_deals,
    page_deals,
)

router = APIRouter(prefix="/accounts/{account_id}/history", tags=["history"])

SideFilter = Literal["buy", "sell"]
ResultFilter = Literal["win", "loss", "breakeven"]
SourceFilter = Literal["smart", "manual", "unknown"]


async def _owned_account(
    session: AsyncSession,
    user: User,
    account_id: UUID,
) -> BrokerAccount:
    account = await session.scalar(
        select(BrokerAccount).where(
            BrokerAccount.id == account_id,
            BrokerAccount.user_id == user.id,
        )
    )
    if account is None:
        raise AppError(ErrorCode.NOT_FOUND, "Account not found", status_code=404)
    return account


def _range(start: datetime | None, end: datetime | None) -> tuple[datetime, datetime]:
    resolved_end = end or datetime.now(UTC)
    resolved_start = start or resolved_end - timedelta(days=30)
    if resolved_start.tzinfo is None or resolved_end.tzinfo is None:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "History bounds must be timezone-aware",
            status_code=422,
        )
    if resolved_end < resolved_start:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "History end is before start",
            status_code=422,
        )
    return resolved_start.astimezone(UTC), resolved_end.astimezone(UTC)


def _filtered(
    deals: list[BrokerDeal],
    *,
    symbol: str | None,
    side: SideFilter | None,
    result: ResultFilter | None,
    source: SourceFilter | None,
) -> list[BrokerDeal]:
    return filter_deals(
        deals,
        symbol=symbol,
        side=BrokerSide(side) if side else None,
        result=result,
        source=DealSource(source) if source else None,
    )


@router.get("", response_model=HistoryPage)
async def read_history(
    account_id: UUID,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    provider: Annotated[HistoryProvider, Depends(get_history_provider)],
    start: datetime | None = None,
    end: datetime | None = None,
    symbol: str | None = None,
    side: SideFilter | None = None,
    result: ResultFilter | None = None,
    source: SourceFilter | None = None,
    cursor: str | None = None,
    limit: int = Query(50, ge=1, le=200),
) -> HistoryPage:
    await _owned_account(session, user, account_id)
    start_utc, end_utc = _range(start, end)
    deals = await provider.read(account_id, start_utc, end_utc)
    filtered = _filtered(
        deals,
        symbol=symbol,
        side=side,
        result=result,
        source=source,
    )
    try:
        return page_deals(filtered, cursor=cursor, limit=limit)
    except (ValueError, UnicodeDecodeError, binascii.Error) as exc:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "Invalid history cursor",
            status_code=422,
        ) from exc


@router.get("/export")
async def export_history(
    account_id: UUID,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    provider: Annotated[HistoryProvider, Depends(get_history_provider)],
    start: datetime | None = None,
    end: datetime | None = None,
    symbol: str | None = None,
    side: SideFilter | None = None,
    result: ResultFilter | None = None,
    source: SourceFilter | None = None,
) -> Response:
    await _owned_account(session, user, account_id)
    start_utc, end_utc = _range(start, end)
    deals = await provider.read(account_id, start_utc, end_utc)
    filtered = _filtered(
        deals,
        symbol=symbol,
        side=side,
        result=result,
        source=source,
    )
    return Response(
        content=export_csv(filtered),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="account-{account_id}-history.csv"'},
    )
