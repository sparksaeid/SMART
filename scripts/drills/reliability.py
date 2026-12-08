"""Reliability drills: migration rollback, Redis drop and targeted recovery suites."""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import asyncpg  # type: ignore[import-untyped]
from redis.asyncio import Redis
from smart_api.services.maintenance import read_maintenance
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]
BASE_URL = os.environ.get(
    "SMART_DATABASE_URL", "postgresql+asyncpg://smart:smart@localhost:5432/smart"
)


async def _admin_connection() -> asyncpg.Connection:
    url = make_url(BASE_URL)
    return await asyncpg.connect(
        host=url.host or "localhost",
        port=url.port or 5432,
        user=url.username or "smart",
        password=url.password or "smart",
        database="postgres",
    )


async def migration_rollback() -> str:
    connection = await _admin_connection()
    try:
        await connection.execute("DROP DATABASE IF EXISTS smart_drill WITH (FORCE)")
        await connection.execute("CREATE DATABASE smart_drill")
    finally:
        await connection.close()
    drill_url = make_url(BASE_URL).set(database="smart_drill").render_as_string(hide_password=False)
    env = {**os.environ, "SMART_DATABASE_URL": drill_url}
    commands = [
        ["uv", "run", "alembic", "upgrade", "head"],
        ["uv", "run", "alembic", "downgrade", "-1"],
        ["uv", "run", "alembic", "upgrade", "head"],
    ]
    for command in commands:
        completed = subprocess.run(  # noqa: ASYNC221, S603
            command,
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode != 0:
            raise RuntimeError(
                f"{' '.join(command)} failed:\n{completed.stdout}\n{completed.stderr}"
            )
    connection = await _admin_connection()
    try:
        await connection.execute("DROP DATABASE IF EXISTS smart_drill WITH (FORCE)")
    finally:
        await connection.close()
    return "upgrade -> downgrade -1 -> upgrade head on a disposable database"


async def redis_drop() -> str:
    redis = Redis.from_url(
        "redis://127.0.0.1:6399/0",
        decode_responses=True,
        socket_connect_timeout=1,
    )
    try:
        try:
            await redis.ping()
            raise RuntimeError("expected the dead Redis port to fail")
        except Exception:  # noqa: S110
            pass
        state = await read_maintenance(redis)
        if state.enabled:
            raise RuntimeError("maintenance must fail open when Redis is down")
        return "dead Redis fails fast; maintenance state fails open"
    finally:
        await redis.aclose()


def targeted_suites() -> str:
    suites = [
        "tests/integration/test_broker_recovery.py",
        "tests/integration/test_backtest_cancel.py",
        "tests/integration/test_paper_runner.py",
        "tests/integration/test_data_sync.py",
        "tests/integration/test_migrations.py",
    ]
    basetemp = Path(tempfile.gettempdir()) / "smart-drills"
    completed = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-m",
            "pytest",
            *suites,
            f"--basetemp={basetemp}",
            "-q",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(completed.stdout + completed.stderr)
    lines = [line.strip() for line in completed.stdout.splitlines() if line.strip()]
    summary = next(
        (line for line in reversed(lines) if "passed" in line or "failed" in line),
        None,
    )
    return summary or f"{len(suites)} reliability suites passed (pytest exit 0)"


async def main() -> None:
    print(f"migration: {await migration_rollback()}")
    print(f"redis: {await redis_drop()}")
    print(f"suites: {targeted_suites()}")


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
