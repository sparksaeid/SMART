"""Queue the deterministic backtest job for a worker process."""

from __future__ import annotations

import asyncio
from typing import Any, Protocol
from uuid import UUID

from arq import create_pool
from arq.connections import ArqRedis, RedisSettings


class BacktestQueueError(RuntimeError):
    """The job could not be queued."""


class BacktestQueue(Protocol):
    async def enqueue(self, run_id: UUID, snapshot: dict[str, Any]) -> None: ...


class ArqBacktestQueue:
    def __init__(self, pool: ArqRedis) -> None:
        self._pool = pool

    async def enqueue(self, run_id: UUID, snapshot: dict[str, Any]) -> None:
        job = await self._pool.enqueue_job(
            "backtest_task",
            str(run_id),
            snapshot,
            _job_id=f"backtest:{run_id}",
        )
        if job is None:
            raise BacktestQueueError("backtest job is already queued")

    async def aclose(self) -> None:
        await self._pool.aclose()


class LazyArqQueue:
    """Create the arq pool on first enqueue so startup does not require Redis."""

    def __init__(self, redis_url: str) -> None:
        self._redis_url = redis_url
        self._queue: ArqBacktestQueue | None = None
        self._lock = asyncio.Lock()

    async def enqueue(self, run_id: UUID, snapshot: dict[str, Any]) -> None:
        if self._queue is None:
            async with self._lock:
                if self._queue is None:
                    try:
                        pool = await create_pool(RedisSettings.from_dsn(self._redis_url))
                    except Exception as exc:
                        raise BacktestQueueError("redis is unavailable") from exc
                    self._queue = ArqBacktestQueue(pool)
        await self._queue.enqueue(run_id, snapshot)

    async def aclose(self) -> None:
        if self._queue is not None:
            await self._queue.aclose()


class MemoryBacktestQueue:
    """In-process queue for tests and single-process demos."""

    def __init__(self) -> None:
        self.jobs: list[tuple[UUID, dict[str, Any]]] = []

    async def enqueue(self, run_id: UUID, snapshot: dict[str, Any]) -> None:
        self.jobs.append((run_id, snapshot))
