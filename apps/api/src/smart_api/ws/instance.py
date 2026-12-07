"""Tenant-scoped paper instance status/positions/equity/decisions stream."""

from __future__ import annotations

import asyncio
from contextlib import suppress
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from smart_core.config import Settings

from smart_api.auth.jwt import TokenError, decode_access_token
from smart_api.models.user import User
from smart_api.services.instance_stream import snapshot

router = APIRouter()


@router.websocket("/ws/instances/{instance_id}")
async def instance_stream(
    websocket: WebSocket,
    instance_id: UUID,
    token: str | None = Query(default=None),
) -> None:
    settings: Settings = websocket.app.state.settings
    user_id: UUID | None = None
    if token:
        try:
            claims = decode_access_token(token, settings.jwt_secret.get_secret_value())
            user_id = UUID(claims.subject)
        except (TokenError, ValueError):
            user_id = None
    if user_id is None:
        await websocket.close(code=4401)
        return

    factory = websocket.app.state.session_factory
    async with factory() as session:
        user = await session.get(User, user_id)
    if user is None or user.status != "active" or user.deleted_at is not None:
        await websocket.close(code=4401)
        return
    language: Literal["fa", "en"] = "fa" if user.language == "fa" else "en"
    if await snapshot(factory, instance_id, user_id, language) is None:
        await websocket.close(code=4404)
        return

    interval = settings.instance_stream_interval_seconds
    await websocket.accept()

    async def send_updates() -> None:
        while True:
            update = await snapshot(factory, instance_id, user_id, language)
            if update is None:
                await websocket.close(code=4404)
                return
            await websocket.send_json(update.model_dump(mode="json"))
            await asyncio.sleep(interval)

    async def receive_messages() -> None:
        while True:
            message = await websocket.receive_text()
            if message == "ping":
                await websocket.send_json({"type": "pong", "ts": datetime.now(UTC).isoformat()})

    tasks = [
        asyncio.create_task(send_updates()),
        asyncio.create_task(receive_messages()),
    ]
    try:
        _done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
    except WebSocketDisconnect:
        pass
    finally:
        for task in tasks:
            task.cancel()
        with suppress(RuntimeError):
            await websocket.close()
