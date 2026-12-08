"""arq worker entrypoint for queued backtests."""

from __future__ import annotations

import asyncio
import os
import threading
from contextlib import suppress
from typing import Any, ClassVar, cast
from uuid import UUID

from arq import cron
from arq.connections import RedisSettings
from arq.typing import WorkerCoroutine
from redis.asyncio import Redis
from smart_core.config import Settings, get_settings

from smart_worker.health import worker_health_task
from smart_worker.jobs.backtest import BacktestJob
from smart_worker.jobs.executor import build_executor
from smart_worker.jobs.repository import (
    DatabaseBacktestRepository,
    RedisProgressPublisher,
)

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")


async def backtest_task(
    context: dict[str, Any],
    run_id: str,
    _snapshot: dict[str, Any],
) -> dict[str, Any]:
    del _snapshot
    repository: DatabaseBacktestRepository = context["repository"]
    settings: Settings = context["settings"]
    redis: Redis = context["redis"]
    identifier = UUID(run_id)
    run = repository.load_run(identifier)
    if run is None or run.status != "queued":
        return {"run_id": run_id, "status": "ignored"}

    canceled = threading.Event()
    watcher = asyncio.create_task(_watch_cancel(redis, identifier, canceled))
    try:
        executor = build_executor(run, repository, settings, cancel=canceled.is_set)
        outcome = await asyncio.to_thread(
            BacktestJob(repository).run,
            identifier,
            run.snapshot,
            executor,
        )
        return {"run_id": run_id, "status": "done", "summary": outcome.summary}
    finally:
        watcher.cancel()
        with suppress(asyncio.CancelledError):
            await watcher


async def _watch_cancel(
    redis: Redis,
    run_id: UUID,
    canceled: threading.Event,
) -> None:
    while not canceled.is_set():
        if await redis.exists(f"backtest:cancel:{run_id}"):
            canceled.set()
            return
        await asyncio.sleep(0.5)


async def startup(context: dict[str, Any]) -> None:
    settings = get_settings()
    publisher = RedisProgressPublisher(settings.redis_url)
    context["settings"] = settings
    context["repository"] = DatabaseBacktestRepository(
        settings.database_url,
        artifacts_root=settings.data_dir / "artifacts",
        publisher=publisher,
    )
    context["redis"] = Redis.from_url(settings.redis_url, decode_responses=True)


async def shutdown(context: dict[str, Any]) -> None:
    repository: DatabaseBacktestRepository | None = context.get("repository")
    if repository is not None:
        repository.close()
    redis: Redis | None = context.get("redis")
    if redis is not None:
        await redis.aclose()


class WorkerSettings:
    functions: ClassVar[list[Any]] = [backtest_task]
    cron_jobs: ClassVar[list[Any]] = [
        cron(cast(WorkerCoroutine, worker_health_task), second={0, 30}, run_at_startup=True)
    ]
    redis_settings = RedisSettings.from_dsn(REDIS_URL)
    on_startup = startup
    on_shutdown = shutdown
