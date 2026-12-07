"""Tenant-scoped account/positions WebSocket."""

from __future__ import annotations

import asyncio
from contextlib import suppress
from datetime import UTC, datetime
from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from smart_brokers.errors import BrokerError
from smart_core.config import Settings
from smart_core.crypto import CredentialCipher, CryptoError
from sqlalchemy import select

from smart_api.auth.jwt import TokenError, decode_access_token
from smart_api.models.account import BrokerAccount
from smart_api.models.user import User
from smart_api.services.account_stream import (
    AccountStreamProvider,
    StreamCredentials,
)
from smart_api.services.broker_accounts import decrypt_credentials

router = APIRouter()


def _subject(token: str, settings: Settings) -> UUID | None:
    try:
        claims = decode_access_token(token, settings.jwt_secret.get_secret_value())
        return UUID(claims.subject)
    except (TokenError, ValueError):
        return None


@router.websocket("/ws/accounts/{account_id}")
async def account_stream(
    websocket: WebSocket,
    account_id: UUID,
    token: Annotated[str | None, Query()] = None,
) -> None:
    settings: Settings = websocket.app.state.settings
    subject = _subject(token, settings) if token else None
    if subject is None:
        await websocket.close(code=4401)
        return

    factory = websocket.app.state.session_factory
    stream_credentials: StreamCredentials | None = None
    async with factory() as session:
        user = await session.get(User, subject)
        if user is None or user.status != "active" or user.deleted_at is not None:
            await websocket.close(code=4401)
            return
        account = await session.scalar(
            select(BrokerAccount).where(
                BrokerAccount.id == account_id,
                BrokerAccount.user_id == user.id,
            )
        )
        if account is None:
            await websocket.close(code=4404)
            return
        try:
            login, password = await decrypt_credentials(
                session,
                account,
                CredentialCipher.from_settings(settings),
            )
            stream_credentials = StreamCredentials(
                login=int(login),
                password=password,
                server=account.server,
            )
        except (CryptoError, ValueError):
            stream_credentials = None

    provider = cast(AccountStreamProvider, websocket.app.state.account_stream)
    interval = settings.account_stream_interval_seconds
    heartbeat = settings.account_stream_heartbeat_seconds
    await websocket.accept()

    async def send_updates() -> None:
        while True:
            try:
                update = (
                    await provider.read(account_id, stream_credentials)
                    if stream_credentials is not None
                    else None
                )
            except BrokerError:
                update = None
            if update is None:
                await websocket.send_json({"type": "unavailable"})
            else:
                await websocket.send_json(update.model_dump(mode="json"))
            await asyncio.sleep(interval)

    async def receive_messages() -> None:
        while True:
            message = await websocket.receive_text()
            if message == "ping":
                await websocket.send_json({"type": "pong", "ts": datetime.now(UTC).isoformat()})

    async def send_heartbeat() -> None:
        while True:
            await asyncio.sleep(heartbeat)
            await websocket.send_json({"type": "heartbeat", "ts": datetime.now(UTC).isoformat()})

    tasks = [
        asyncio.create_task(send_updates()),
        asyncio.create_task(receive_messages()),
        asyncio.create_task(send_heartbeat()),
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
