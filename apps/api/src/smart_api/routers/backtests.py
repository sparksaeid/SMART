"""Backtest result and trade APIs backed by versioned artifacts."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from smart_core.errors import AppError, ErrorCode
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.auth.dependencies import get_current_user
from smart_api.deps import get_session
from smart_api.models.backtest import BacktestArtifact, BacktestRun
from smart_api.models.user import User
from smart_api.schemas.backtest_result import (
    BacktestResultResponse,
    BacktestTradesResponse,
    EquityPointOut,
    EquitySeries,
    TradeOut,
)
from smart_api.services.backtest_results import (
    SCHEMA_VERSION,
    BacktestArtifactError,
    artifact_root,
    count_rows,
    downsample,
    read_equity,
    read_trades,
    resolve_artifact,
)

router = APIRouter(prefix="/backtests", tags=["backtests"])


@router.get("/{run_id}/result", response_model=BacktestResultResponse)
async def get_result(
    run_id: UUID,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    max_points: int = Query(default=500, ge=2, le=2000),
) -> BacktestResultResponse:
    run = await _owned_run(session, user, run_id)
    if run.status != "done":
        raise AppError(ErrorCode.CONFLICT, "Backtest is not finished", status_code=409)

    root = artifact_root(request.app.state.settings)
    equity_path = await _artifact_path(session, root, run_id, "equity")
    trades_path = await _artifact_path(session, root, run_id, "trades")
    try:
        points, trades_total = read_equity(equity_path), count_rows(trades_path)
    except (BacktestArtifactError, OSError) as exc:
        raise _unavailable() from exc

    sampled, stride = downsample(points, max_points)
    return BacktestResultResponse(
        run_id=run.id,
        status=run.status,
        schema_version=SCHEMA_VERSION,
        summary=run.summary or {},
        data_version=run.data_version,
        equity=EquitySeries(
            points=[EquityPointOut(time=point.time, equity=point.equity) for point in sampled],
            total_points=len(points),
            stride=stride,
            downsampled=len(sampled) < len(points),
        ),
        trades_total=trades_total,
        finished_at=run.finished_at,
    )


@router.get("/{run_id}/trades", response_model=BacktestTradesResponse)
async def get_trades(
    run_id: UUID,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    cursor: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
) -> BacktestTradesResponse:
    run = await _owned_run(session, user, run_id)
    if run.status != "done":
        raise AppError(ErrorCode.CONFLICT, "Backtest is not finished", status_code=409)

    root = artifact_root(request.app.state.settings)
    trades_path = await _artifact_path(session, root, run_id, "trades")
    try:
        trades = read_trades(trades_path)
    except (BacktestArtifactError, OSError) as exc:
        raise _unavailable() from exc

    window = trades[cursor : cursor + limit]
    next_cursor = cursor + limit if cursor + limit < len(trades) else None
    return BacktestTradesResponse(
        items=[
            TradeOut(
                side=trade.side,
                entry_time=trade.entry_time,
                exit_time=trade.exit_time,
                pnl=trade.pnl,
                r_multiple=trade.r_multiple,
                symbol=trade.symbol,
            )
            for trade in window
        ],
        total=len(trades),
        next_cursor=next_cursor,
    )


async def _owned_run(session: AsyncSession, user: User, run_id: UUID) -> BacktestRun:
    run = await session.scalar(
        select(BacktestRun).where(
            BacktestRun.id == run_id,
            BacktestRun.user_id == user.id,
        )
    )
    if run is None:
        raise AppError(ErrorCode.NOT_FOUND, "Backtest not found", status_code=404)
    return run


async def _artifact_path(
    session: AsyncSession,
    root: Path,
    run_id: UUID,
    kind: str,
) -> Path:
    relative = await session.scalar(
        select(BacktestArtifact.path).where(
            BacktestArtifact.run_id == run_id,
            BacktestArtifact.kind == kind,
        )
    )
    if relative is None:
        raise _unavailable()
    try:
        return resolve_artifact(root, str(relative))
    except BacktestArtifactError as exc:
        raise _unavailable() from exc


def _unavailable() -> AppError:
    return AppError(
        ErrorCode.INTERNAL_ERROR,
        "Backtest artifact is unavailable",
        status_code=500,
    )
