"""arq worker entrypoint for queued backtests."""

from __future__ import annotations

import asyncio
import os
import threading
from contextlib import suppress
from datetime import timedelta
from typing import Any, ClassVar, cast
from uuid import UUID

from arq import cron
from arq.connections import RedisSettings
from arq.typing import WorkerCoroutine
from redis.asyncio import Redis
from smart_brokers.errors import BrokerError
from smart_brokers.mt5.client import Mt5Client, Mt5Credentials, load_mt5_client
from smart_brokers.mt5.gateway import Mt5MonitorGateway
from smart_brokers.mt5.marketdata import Mt5MarketDataProvider
from smart_core.config import Settings, get_settings
from smart_marketdata.symbols import SymbolRegistry

from smart_worker.health import worker_health_task
from smart_worker.jobs.backtest import BacktestJob
from smart_worker.jobs.executor import build_executor
from smart_worker.jobs.repository import (
    DatabaseBacktestRepository,
    RedisProgressPublisher,
)
from smart_worker.paper.runtime import PaperRuntime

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


async def paper_tick_task(context: dict[str, Any]) -> dict[str, int]:
    runtime: PaperRuntime | None = context.get("paper_runtime")
    if runtime is None:
        return {"processed": 0}
    processed = await runtime.run_due()
    return {"processed": processed}


def _paper_provider(settings: Settings) -> Mt5MarketDataProvider | None:
    if not settings.mt5_data_configured:
        return None
    client: Mt5Client
    if settings.mt5_bridge_configured:
        try:
            from smart_worker.terminals.bridge import BridgeMt5Client, SocketBridgeChannel

            client = BridgeMt5Client(
                SocketBridgeChannel.connect(
                    settings.mt5_bridge_host,
                    settings.mt5_bridge_port,
                )
            )
        except (OSError, BrokerError):
            return None
    else:
        try:
            client = load_mt5_client()
        except BrokerError:
            return None
    gateway = Mt5MonitorGateway(
        client,
        Mt5Credentials(
            login=settings.mt5_data_login,
            password=settings.mt5_data_password.get_secret_value(),
            server=settings.mt5_data_server,
            terminal_path=settings.mt5_data_terminal_path,
        ),
        symbols=SymbolRegistry.from_yaml(settings.brokers_config_path),
        broker_id=settings.mt5_data_broker,
        server_utc_offset=timedelta(hours=settings.mt5_server_utc_offset_hours),
    )
    return Mt5MarketDataProvider(gateway, poll_seconds=settings.mt5_data_poll_seconds)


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
    provider = _paper_provider(settings)
    if provider is not None:
        try:
            await provider.connect()
        except Exception:
            provider = None
    if provider is not None:
        context["paper_provider"] = provider
        context["paper_runtime"] = PaperRuntime(
            database_url=settings.database_url,
            strategies_root=settings.strategies_dir,
            provider=provider,
            owner=f"worker-{os.getpid()}",
        )


async def shutdown(context: dict[str, Any]) -> None:
    runtime: PaperRuntime | None = context.get("paper_runtime")
    if runtime is not None:
        runtime.close()
    provider: Mt5MarketDataProvider | None = context.get("paper_provider")
    if provider is not None:
        with suppress(Exception):
            await provider.disconnect()
    repository: DatabaseBacktestRepository | None = context.get("repository")
    if repository is not None:
        repository.close()
    redis: Redis | None = context.get("redis")
    if redis is not None:
        await redis.aclose()


class WorkerSettings:
    functions: ClassVar[list[Any]] = [backtest_task]
    cron_jobs: ClassVar[list[Any]] = [
        cron(cast(WorkerCoroutine, worker_health_task), second={0, 30}, run_at_startup=True),
        cron(cast(WorkerCoroutine, paper_tick_task), second={0, 10, 20, 30, 40, 50}),
    ]
    redis_settings = RedisSettings.from_dsn(REDIS_URL)
    on_startup = startup
    on_shutdown = shutdown
