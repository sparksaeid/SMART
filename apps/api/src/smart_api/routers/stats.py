"""Tenant-scoped account statistics over the history provider."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from smart_core.errors import AppError, ErrorCode
from smart_engine.account_stats import compute_account_stats
from smart_engine.metrics import Trade
from smart_engine.types import Side
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.auth.dependencies import get_current_user
from smart_api.deps import get_history_provider, get_session
from smart_api.models.account import BrokerAccount
from smart_api.models.user import User
from smart_api.schemas.stats import AccountStatsResponse, DailyPnlResponse
from smart_api.services.history import HistoryProvider

router = APIRouter(prefix="/accounts/{account_id}/stats", tags=["stats"])


@router.get("", response_model=AccountStatsResponse)
async def read_stats(
    account_id: UUID,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    provider: Annotated[HistoryProvider, Depends(get_history_provider)],
) -> AccountStatsResponse:
    account = await session.scalar(
        select(BrokerAccount).where(
            BrokerAccount.id == account_id,
            BrokerAccount.user_id == user.id,
        )
    )
    if account is None:
        raise AppError(ErrorCode.NOT_FOUND, "Account not found", status_code=404)
    now = datetime.now(UTC)
    deals = await provider.read(account_id, now - timedelta(days=90), now)
    trades = [
        Trade(
            side=Side.BUY if deal.side.value == "buy" else Side.SELL,
            entry_time=deal.closed_at,
            exit_time=deal.closed_at,
            pnl=deal.profit,
        )
        for deal in deals
    ]
    stats = compute_account_stats(trades, now=now)
    return AccountStatsResponse(
        pnl_today=stats.pnl_today,
        pnl_week=stats.pnl_week,
        pnl_month=stats.pnl_month,
        total_trades=stats.total_trades,
        wins=stats.wins,
        losses=stats.losses,
        breakeven=stats.breakeven,
        win_rate=stats.win_rate,
        profit_factor=stats.profit_factor,
        avg_r=stats.avg_r,
        max_drawdown=stats.max_drawdown,
        best_trade=stats.best_trade,
        worst_trade=stats.worst_trade,
        calendar=[
            DailyPnlResponse(day=day.day, profit=day.profit, trades=day.trades)
            for day in stats.calendar
        ],
        as_of=now,
    )
