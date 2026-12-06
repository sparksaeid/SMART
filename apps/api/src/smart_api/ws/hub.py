"""Progress fan-out for backtest WebSocket clients."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any, Protocol
from uuid import UUID


class ProgressHub(Protocol):
    async def publish(self, run_id: UUID, message: dict[str, Any]) -> None: ...

    def subscribe(self, run_id: UUID) -> AsyncIterator[dict[str, Any]]: ...


class MemoryProgressHub:
    """In-process hub used by tests and single-process demos."""

    def __init__(self) -> None:
        self._subscribers: dict[
            UUID, list[tuple[asyncio.AbstractEventLoop, asyncio.Queue[dict[str, Any]]]]
        ] = {}

    def subscriber_count(self, run_id: UUID) -> int:
        return len(self._subscribers.get(run_id, ()))

    async def publish(self, run_id: UUID, message: dict[str, Any]) -> None:
        for loop, queue in list(self._subscribers.get(run_id, ())):
            loop.call_soon_threadsafe(queue.put_nowait, message)

    async def _stream(self, run_id: UUID) -> AsyncIterator[dict[str, Any]]:
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._subscribers.setdefault(run_id, []).append((loop, queue))
        try:
            while True:
                yield await queue.get()
        finally:
            self._subscribers.get(run_id, []).remove((loop, queue))

    def subscribe(self, run_id: UUID) -> AsyncIterator[dict[str, Any]]:
        return self._stream(run_id)


class RedisProgressHub:
    def __init__(self, redis: Any) -> None:
        self._redis = redis

    @staticmethod
    def channel(run_id: UUID) -> str:
        return f"backtest:{run_id}"

    async def publish(self, run_id: UUID, message: dict[str, Any]) -> None:
        await self._redis.publish(self.channel(run_id), json.dumps(message))

    async def _stream(self, run_id: UUID) -> AsyncIterator[dict[str, Any]]:
        pubsub = self._redis.pubsub()
        await pubsub.subscribe(self.channel(run_id))
        try:
            async for message in pubsub.listen():
                if message.get("type") == "message":
                    yield json.loads(message["data"])
        finally:
            await pubsub.unsubscribe(self.channel(run_id))
            await pubsub.aclose()

    def subscribe(self, run_id: UUID) -> AsyncIterator[dict[str, Any]]:
        return self._stream(run_id)
