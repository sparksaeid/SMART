"""Backtest result and trade APIs backed by versioned artifacts."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from smart_core.errors import AppError, ErrorCode
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.auth.dependencies import get_current_user
from smart_api.deps import get_session
from smart_api.models.backtest import BacktestArtifact, BacktestRun
from smart_api.models.user import User
from smart_api.schemas.backtest import BacktestRequest
from smart_api.schemas.backtest_candles import BacktestCandlesResponse, CandleOut
from smart_api.schemas.backtest_compare import (
    BacktestCompareResponse,
    CompareRequest,
    CompareRun,
)
from smart_api.schemas.backtest_result import (
    BacktestResultResponse,
    BacktestTradesResponse,
    EquityPointOut,
    EquitySeries,
    TradeOut,
)
from smart_api.schemas.backtest_run import (
    BacktestCancelResponse,
    BacktestRunListResponse,
    BacktestRunResponse,
    BacktestSubmitResponse,
)
from smart_api.services.backtest_candles import CandleReadError, read_run_candles
from smart_api.services.backtest_compare import compare_summaries
from smart_api.services.backtest_cursor import decode_cursor, encode_cursor
from smart_api.services.backtest_queue import BacktestQueue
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
from smart_api.services.backtest_service import cancel_run
from smart_api.services.backtest_submit import submit_backtest

router = APIRouter(prefix="/backtests", tags=["backtests"])


@router.post("", response_model=BacktestSubmitResponse, status_code=202)
async def submit(
    payload: BacktestRequest,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> BacktestSubmitResponse:
    queue = cast(BacktestQueue, request.app.state.backtest_queue)
    outcome = await submit_backtest(
        session,
        user,
        payload,
        settings=request.app.state.settings,
        queue=queue,
        request=request,
    )
    run = outcome.run
    return BacktestSubmitResponse(
        run_id=run.id,
        status=run.status,
        cached=outcome.cached,
        cache_key=run.cache_key,
        summary=run.summary if outcome.cached else None,
    )


@router.get("", response_model=BacktestRunListResponse)
async def list_runs(
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: int = Query(default=20, ge=1, le=50),
    cursor: str | None = Query(default=None, max_length=256),
) -> BacktestRunListResponse:
    statement = select(BacktestRun).where(BacktestRun.user_id == user.id)
    if cursor:
        try:
            created_at, cursor_id = decode_cursor(cursor)
        except ValueError as exc:
            raise AppError(ErrorCode.VALIDATION_ERROR, "Invalid cursor", status_code=422) from exc
        statement = statement.where(
            or_(
                BacktestRun.created_at < created_at,
                and_(
                    BacktestRun.created_at == created_at,
                    BacktestRun.id < cursor_id,
                ),
            )
        )
    rows = (
        await session.scalars(
            statement.order_by(BacktestRun.created_at.desc(), BacktestRun.id.desc()).limit(
                limit + 1
            )
        )
    ).all()
    items = rows[:limit]
    next_cursor = encode_cursor(items[-1].created_at, items[-1].id) if len(rows) > limit else None
    return BacktestRunListResponse(
        items=[_run_response(run) for run in items],
        next_cursor=next_cursor,
    )


@router.post("/compare", response_model=BacktestCompareResponse)
async def compare(
    payload: CompareRequest,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> BacktestCompareResponse:
    rows = (
        await session.scalars(
            select(BacktestRun).where(
                BacktestRun.id.in_(payload.run_ids),
                BacktestRun.user_id == user.id,
            )
        )
    ).all()
    if len(rows) != 2:
        raise AppError(ErrorCode.NOT_FOUND, "Backtest not found", status_code=404)
    if any(run.status != "done" for run in rows):
        raise AppError(ErrorCode.CONFLICT, "Backtest is not finished", status_code=409)
    by_id = {run.id: run for run in rows}
    first, second = (by_id[run_id] for run_id in payload.run_ids)
    return BacktestCompareResponse(
        runs=[_compare_run(first), _compare_run(second)],
        deltas=compare_summaries(first.summary or {}, second.summary or {}),
    )


@router.get("/{run_id}", response_model=BacktestRunResponse)
async def get_run(
    run_id: UUID,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> BacktestRunResponse:
    return _run_response(await _owned_run(session, user, run_id))


@router.post("/{run_id}/cancel", response_model=BacktestCancelResponse)
async def cancel(
    run_id: UUID,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> BacktestCancelResponse:
    run = await _owned_run(session, user, run_id)
    if run.status not in {"queued", "running"}:
        return BacktestCancelResponse(run_id=run.id, status=run.status, accepted=False)
    accepted = await cancel_run(
        session,
        request.app.state.redis,
        user,
        run.id,
        request=request,
    )
    return BacktestCancelResponse(run_id=run.id, status=run.status, accepted=accepted)


@router.get("/{run_id}/candles", response_model=BacktestCandlesResponse)
async def get_candles(
    run_id: UUID,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    max_points: int = Query(default=300, ge=50, le=1000),
) -> BacktestCandlesResponse:
    run = await _owned_run(session, user, run_id)
    if run.status != "done":
        raise AppError(ErrorCode.CONFLICT, "Backtest is not finished", status_code=409)
    try:
        data = read_run_candles(
            request.app.state.settings,
            run.request_snapshot,
            max_points,
        )
    except CandleReadError as exc:
        raise AppError(
            ErrorCode.INTERNAL_ERROR,
            "Candles are unavailable",
            status_code=500,
        ) from exc
    return BacktestCandlesResponse(
        run_id=run.id,
        symbol=data.symbol,
        timeframe=data.timeframe,
        candles=[
            CandleOut(
                time=candle.open_time,
                open=candle.open,
                high=candle.high,
                low=candle.low,
                close=candle.close,
            )
            for candle in data.candles
        ],
        total_points=data.total_points,
        stride=data.stride,
        downsampled=len(data.candles) < data.total_points,
    )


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
                entry_price=trade.entry_price,
                exit_price=trade.exit_price,
            )
            for trade in window
        ],
        total=len(trades),
        next_cursor=next_cursor,
    )


def _compare_run(run: BacktestRun) -> CompareRun:
    snapshot = run.request_snapshot or {}
    symbols = snapshot.get("symbols") or ["—"]
    return CompareRun(
        run_id=run.id,
        symbol=str(symbols[0]),
        timeframe=str(snapshot.get("timeframe") or "—"),
    )


def _run_response(run: BacktestRun) -> BacktestRunResponse:
    return BacktestRunResponse(
        id=run.id,
        status=run.status,
        progress=run.progress,
        simulated_at=run.simulated_at,
        summary=run.summary,
        error=run.error,
        data_version=run.data_version,
        created_at=run.created_at,
        started_at=run.started_at,
        finished_at=run.finished_at,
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
