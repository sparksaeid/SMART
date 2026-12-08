"""HTTP and WebSocket load probe for the local API."""

from __future__ import annotations

import asyncio
import json
import os
import statistics
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import asyncpg  # type: ignore[import-untyped]
import httpx
import websockets
from smart_api.auth.jwt import create_access_token
from sqlalchemy.engine import make_url

BASE_URL = os.environ.get("SMART_LOAD_URL", "http://127.0.0.1:8099")
DATABASE_URL = os.environ.get(
    "SMART_DATABASE_URL", "postgresql+asyncpg://smart:smart@localhost:5432/smart"
)
JWT_SECRET = os.environ.get("JWT_SECRET", "load-test-secret-" + "x" * 24)
WORKERS = int(os.environ.get("SMART_LOAD_WORKERS", "20"))
REQUESTS = int(os.environ.get("SMART_LOAD_REQUESTS", "40"))


async def _connect() -> asyncpg.Connection:
    url = make_url(DATABASE_URL)
    return await asyncpg.connect(
        host=url.host or "localhost",
        port=url.port or 5432,
        user=url.username or "smart",
        password=url.password or "smart",
        database=url.database or "smart",
    )


async def seed() -> tuple[UUID, UUID, int]:
    connection = await _connect()
    try:
        await connection.execute("DELETE FROM users WHERE telegram_id = $1", 9801)
        user = await connection.fetchrow(
            """
            INSERT INTO users (id, telegram_id, username, language, timezone, theme, role,
                               status, plan, created_at, updated_at)
            VALUES (gen_random_uuid(), 9801, 'load_user', 'en', 'UTC', 'dark', 'user',
                    'active', 'free', now(), now())
            RETURNING id
            """
        )
        strategy = await connection.fetchrow("SELECT id FROM strategies WHERE key = 'load_test'")
        if strategy is None:
            strategy = await connection.fetchrow(
                """
                INSERT INTO strategies (id, key, name, description, status, created_at, updated_at)
                VALUES (gen_random_uuid(), 'load_test', 'Load', 'Load.', 'active', now(), now())
                RETURNING id
                """
            )
        version = await connection.fetchrow(
            "SELECT id FROM strategy_versions WHERE strategy_id = $1 AND version = '1.0.0'",
            strategy["id"],
        )
        if version is None:
            version = await connection.fetchrow(
                """
                INSERT INTO strategy_versions
                    (id, strategy_id, version, changelog_en, changelog_fa, params_schema,
                     defaults, min_engine_version, content_hash, status, published_at,
                     created_at, updated_at)
                VALUES (gen_random_uuid(), $1, '1.0.0', 'Load.', 'بار.', '{}'::jsonb, '{}'::jsonb,
                        '1.0.0', 'sha256:' || repeat('a', 64), 'published', now(), now(), now())
                RETURNING id
                """,
                strategy["id"],
            )
        instance = await connection.fetchrow(
            """
            INSERT INTO strategy_instances
                (id, user_id, strategy_version_id, name, params, symbols, timeframe,
                 status, mode, paper_status, created_at, updated_at)
            VALUES (gen_random_uuid(), $1, $2, 'Load EURUSD', '{}'::jsonb, '["EURUSD"]'::jsonb,
                    'M15', 'active', 'paper', 'paused', now(), now())
            RETURNING id
            """,
            user["id"],
            version["id"],
        )
        return UUID(str(user["id"])), UUID(str(instance["id"])), 9801
    finally:
        await connection.close()


def token_for(user_id: UUID) -> str:
    return create_access_token(str(user_id), JWT_SECRET)


def percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, round(fraction * (len(ordered) - 1)))
    return ordered[index]


async def http_probe(token: str) -> dict[str, Any]:
    latencies: list[float] = []
    errors = 0
    statuses: Counter[int] = Counter()
    headers = {"Authorization": f"Bearer {token}"}

    async def worker(client: httpx.AsyncClient) -> None:
        nonlocal errors
        for _ in range(REQUESTS):
            started = time.perf_counter()
            try:
                response = await client.get("/api/v1/me", headers=headers)
                statuses[response.status_code] += 1
                if response.status_code != 200:
                    errors += 1
            except Exception:
                statuses[0] += 1
                errors += 1
            latencies.append((time.perf_counter() - started) * 1000)

    async with httpx.AsyncClient(base_url=BASE_URL, timeout=10) as client:
        await asyncio.gather(*(worker(client) for _ in range(WORKERS)))

    return {
        "requests": len(latencies),
        "concurrency": WORKERS,
        "status_counts": dict(statuses),
        "errors": errors,
        "error_rate": round(errors / max(len(latencies), 1), 4),
        "p50_ms": round(percentile(latencies, 0.50), 2),
        "p95_ms": round(percentile(latencies, 0.95), 2),
        "p99_ms": round(percentile(latencies, 0.99), 2),
        "mean_ms": round(statistics.mean(latencies), 2),
    }


async def ws_probe(token: str, instance_id: UUID) -> dict[str, Any]:
    url = BASE_URL.replace("http://", "ws://").replace("https://", "wss://")
    first: list[float] = []
    pings: list[float] = []
    for _ in range(5):
        async with websockets.connect(
            f"{url}/api/v1/ws/instances/{instance_id}?token={token}",
            open_timeout=10,
        ) as socket:
            started = time.perf_counter()
            await socket.recv()
            first.append((time.perf_counter() - started) * 1000)
            started = time.perf_counter()
            await socket.send("ping")
            while True:
                message = json.loads(await socket.recv())
                if message.get("type") == "pong":
                    break
            pings.append((time.perf_counter() - started) * 1000)
    return {
        "connections": 5,
        "first_snapshot_p95_ms": round(percentile(first, 0.95), 2),
        "ping_p95_ms": round(percentile(pings, 0.95), 2),
    }


async def main() -> None:
    user_id, instance_id, _telegram = await seed()
    token = token_for(user_id)
    http = await http_probe(token)
    websocket = await ws_probe(token, instance_id)
    report = {
        "generated_at": datetime.now(UTC).isoformat(),
        "base_url": BASE_URL,
        "http": http,
        "websocket": websocket,
    }
    print(json.dumps(report, indent=2))
    target = os.environ.get("SMART_LOAD_REPORT")
    if target:
        payload = json.dumps(report, indent=2) + "\n"
        await asyncio.to_thread(Path(target).write_text, payload, encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
