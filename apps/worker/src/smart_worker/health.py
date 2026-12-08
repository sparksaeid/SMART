"""Worker heartbeat consumed by the admin health dashboard."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from typing import Any

from redis.asyncio import Redis
from smart_core.health import ARQ_QUEUE_KEY, WORKER_HEALTH_KEY, WORKER_HEALTH_TTL_SECONDS


async def record_worker_health(
    redis: Redis,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    moment = now or datetime.now(UTC)
    payload: dict[str, Any] = {
        "at": moment.isoformat(),
        "pid": os.getpid(),
        "queue": ARQ_QUEUE_KEY,
    }
    await redis.set(
        WORKER_HEALTH_KEY,
        json.dumps(payload),
        ex=WORKER_HEALTH_TTL_SECONDS,
    )
    return payload


async def worker_health_task(context: dict[Any, Any]) -> dict[str, Any]:
    redis: Redis = context["redis"]
    return await record_worker_health(redis)
