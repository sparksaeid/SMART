"""Authenticated backtest progress WebSocket."""

from __future__ import annotations

import asyncio
from uuid import UUID

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from smart_core.config import Settings
from sqlalchemy import select

from smart_api.auth.jwt import TokenError, decode_access_token
from smart_api.models.backtest import BacktestRun
from smart_api.models.user import User

router = APIRouter()
HEARTBEAT_SECONDS = 15.0
_TERMINAL = {"done", "failed", "canceled"}


@router.websocket("/ws/backtests/{run_id}")
async def backtest_progress(
    websocket: WebSocket,
    run_id: UUID,
    token: str = Query(...),
) -> None:
    settings: Settings = websocket.app.state.settings
    try:
        claims = decode_access_token(token, settings.jwt_secret.get_secret_value())
        user_id = UUID(claims.subject)
    except (TokenError, ValueError):
        await websocket.close(code=4401)
        return

    factory = websocket.app.state.session_factory
    async with factory() as session:
        user = await session.get(User, user_id)
        run = await session.scalar(
            select(BacktestRun).where(
                BacktestRun.id == run_id,
                BacktestRun.user_id == user_id,
            )
        )
        if user is None or run is None:
            await websocket.close(code=4404)
            return

    await websocket.accept()
    hub = websocket.app.state.progress_hub
    stream = hub.subscribe(run_id).__aiter__()
    try:
        while True:
            try:
                message = await asyncio.wait_for(anext(stream), timeout=HEARTBEAT_SECONDS)
            except TimeoutError:
                await websocket.send_json({"type": "heartbeat"})
                continue
            except StopAsyncIteration:
                break
            await websocket.send_json(message)
            if message.get("status") in _TERMINAL:
                break
    except WebSocketDisconnect:
        pass
    finally:
        await stream.aclose()
        await websocket.close()
