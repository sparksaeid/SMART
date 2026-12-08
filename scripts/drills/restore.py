"""Backup and restore drill using the local Postgres container."""

from __future__ import annotations

import asyncio
import os
import subprocess
import tarfile
import tempfile
from pathlib import Path

import asyncpg  # type: ignore[import-untyped]

CONTAINER = os.environ.get("SMART_PG_CONTAINER", "smart-dev-postgres-1")
SOURCE_DB = os.environ.get("SMART_DRILL_SOURCE_DB", "smart")
RESTORE_DB = "smart_restore"
DUMP = "/smart_restore.dump"
TABLES = ("users", "strategy_instances", "backtest_runs", "alembic_version")
PASSWORD = os.environ.get("SMART_DRILL_PASSWORD", "smart")
ROOT = Path(__file__).resolve().parents[2]


def docker(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        ["docker", "exec", CONTAINER, *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )


async def counts(database: str) -> dict[str, int]:
    connection = await asyncpg.connect(
        host="localhost",
        port=5432,
        user="smart",
        password=PASSWORD,
        database=database,
    )
    try:
        result: dict[str, int] = {}
        for table in TABLES:
            value = await connection.fetchval(f"SELECT to_regclass('public.{table}')")
            if value is None:
                result[table] = -1
                continue
            result[table] = int(
                await connection.fetchval(f"SELECT count(*) FROM {table}")  # noqa: S608
            )
        return result
    finally:
        await connection.close()


def dump_database() -> None:
    completed = docker("pg_dump", "-U", "smart", "-d", SOURCE_DB, "-Fc", "-f", DUMP)
    if completed.returncode != 0:
        raise RuntimeError(completed.stderr)


def restore_database() -> None:
    drop = f"DROP DATABASE IF EXISTS {RESTORE_DB} WITH (FORCE)"
    for command in (
        ("psql", "-U", "smart", "-d", "postgres", "-c", drop),
        ("createdb", "-U", "smart", RESTORE_DB),
        ("pg_restore", "-U", "smart", "-d", RESTORE_DB, "--no-owner", DUMP),
    ):
        completed = docker(*command)
        if completed.returncode != 0:
            raise RuntimeError(f"{' '.join(command)}: {completed.stderr}")


def drop_restore() -> None:
    docker(
        "psql",
        "-U",
        "smart",
        "-d",
        "postgres",
        "-c",
        f"DROP DATABASE IF EXISTS {RESTORE_DB} WITH (FORCE)",
    )


def candle_snapshot() -> str:
    target = Path(tempfile.gettempdir()) / "smart-candles-drill.tar.gz"
    data = ROOT / "data"
    with tarfile.open(target, "w:gz") as archive:
        if data.exists():
            for path in data.rglob("*"):
                archive.add(path, arcname=path.relative_to(data))
    if not target.exists() or target.stat().st_size == 0:
        raise RuntimeError("candle snapshot is empty")
    return f"{target.name} ({target.stat().st_size} bytes)"


async def main() -> None:
    source = await counts(SOURCE_DB)
    dump_database()
    restore_database()
    try:
        restored = await counts(RESTORE_DB)
    finally:
        drop_restore()
    for table in TABLES:
        if restored[table] != source[table]:
            raise RuntimeError(
                f"{table} mismatch: source={source[table]} restored={restored[table]}"
            )
    print("database: dump -> restore -> row counts match for", ", ".join(TABLES))
    print("candles:", candle_snapshot())


if __name__ == "__main__":
    asyncio.run(main())
