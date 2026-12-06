"""Synchronous persistence and progress fan-out for backtest jobs."""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Protocol
from uuid import UUID

import redis
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine

from smart_worker.artifacts import ArtifactError, ArtifactFile


class JobNotRunnable(RuntimeError):
    """The run was canceled or finalized before this worker reached it."""


class ProgressPublisher(Protocol):
    def publish(self, run_id: UUID, message: dict[str, Any]) -> None: ...


class RedisProgressPublisher:
    def __init__(self, redis_url: str) -> None:
        self._client = redis.Redis.from_url(redis_url, decode_responses=True)

    def publish(self, run_id: UUID, message: dict[str, Any]) -> None:
        self._client.publish(f"backtest:{run_id}", json.dumps(message))

    def close(self) -> None:
        self._client.close()


@dataclass(frozen=True, slots=True)
class WorkerRun:
    run_id: UUID
    status: str
    snapshot: dict[str, Any]
    data_version: str | None = None


class DatabaseBacktestRepository:
    def __init__(
        self,
        database_url: str,
        *,
        artifacts_root: Path,
        publisher: ProgressPublisher | None = None,
        engine: Engine | None = None,
    ) -> None:
        self._engine = engine or create_engine(
            sync_database_url(database_url),
            pool_pre_ping=True,
        )
        self._root = Path(artifacts_root).resolve()
        self._publisher = publisher

    def load_run(self, run_id: UUID) -> WorkerRun | None:
        with self._engine.connect() as connection:
            row = (
                connection.execute(
                    text(
                        "SELECT id, status, request_snapshot, data_version "
                        "FROM backtest_runs WHERE id = :id"
                    ),
                    {"id": run_id},
                )
                .mappings()
                .first()
            )
        if row is None:
            return None
        return WorkerRun(
            run_id=row["id"],
            status=row["status"],
            snapshot=dict(row["request_snapshot"]),
            data_version=row["data_version"],
        )

    def strategy_hash(self, strategy_key: str, version: str) -> str | None:
        with self._engine.connect() as connection:
            return connection.execute(
                text(
                    "SELECT sv.content_hash FROM strategy_versions sv "
                    "JOIN strategies s ON s.id = sv.strategy_id "
                    "WHERE s.key = :key AND sv.version = :version "
                    "AND sv.status = 'published'"
                ),
                {"key": strategy_key, "version": version},
            ).scalar_one_or_none()

    def mark_running(self, run_id: UUID) -> bool:
        with self._engine.begin() as connection:
            return self._update(
                connection,
                "UPDATE backtest_runs SET status = 'running', progress = 0, "
                "started_at = now(), simulated_at = NULL, error = NULL "
                "WHERE id = :id AND status = 'queued' RETURNING id",
                {"id": run_id},
            )

    def update_progress(
        self,
        run_id: UUID,
        percent: int,
        simulated_at: datetime | None,
        equity: Decimal | None = None,
    ) -> None:
        with self._engine.begin() as connection:
            updated = self._update(
                connection,
                "UPDATE backtest_runs SET progress = GREATEST(progress, :percent), "
                "simulated_at = COALESCE(:simulated_at, simulated_at) "
                "WHERE id = :id AND status = 'running' RETURNING progress",
                {"id": run_id, "percent": percent, "simulated_at": simulated_at},
            )
        if updated:
            self._publish(
                run_id,
                {
                    "status": "running",
                    "progress": percent,
                    "simulated_at": simulated_at.isoformat() if simulated_at else None,
                    "equity": format(equity, "f") if equity is not None else None,
                },
            )

    def finalize(
        self,
        run_id: UUID,
        summary: dict[str, Any],
        artifacts: dict[str, ArtifactFile],
        data_version: str | None,
    ) -> None:
        for artifact in artifacts.values():
            self._verify(artifact)
        with self._engine.begin() as connection:
            for artifact in artifacts.values():
                if artifact.kind not in {"equity", "trades"}:
                    continue
                connection.execute(
                    text(
                        "INSERT INTO backtest_artifacts "
                        "(id, run_id, kind, path, size_bytes, content_hash) "
                        "VALUES (:id, :run_id, :kind, :path, :size_bytes, :content_hash) "
                        "ON CONFLICT (run_id, kind) DO UPDATE SET "
                        "path = EXCLUDED.path, size_bytes = EXCLUDED.size_bytes, "
                        "content_hash = EXCLUDED.content_hash"
                    ),
                    {
                        "id": uuid.uuid4(),
                        "run_id": run_id,
                        "kind": artifact.kind,
                        "path": artifact.path,
                        "size_bytes": artifact.size_bytes,
                        "content_hash": artifact.content_hash,
                    },
                )
            updated = self._update(
                connection,
                "UPDATE backtest_runs SET status = 'done', progress = 100, "
                "summary = CAST(:summary AS jsonb), data_version = :data_version, "
                "finished_at = now(), error = NULL "
                "WHERE id = :id AND status = 'running' RETURNING id",
                {
                    "id": run_id,
                    "summary": json.dumps(summary, default=str),
                    "data_version": data_version,
                },
            )
        if not updated:
            raise JobNotRunnable("run is no longer running")
        self._publish(run_id, {"status": "done", "progress": 100})

    def mark_failed(self, run_id: UUID, error: str) -> None:
        with self._engine.begin() as connection:
            updated = self._update(
                connection,
                "UPDATE backtest_runs SET status = 'failed', error = :error, "
                "finished_at = now() WHERE id = :id "
                "AND status IN ('queued', 'running') RETURNING id",
                {"id": run_id, "error": error[:2000]},
            )
        if updated:
            self._publish(run_id, {"status": "failed", "error": "Backtest failed"})

    def mark_canceled(self, run_id: UUID) -> None:
        with self._engine.begin() as connection:
            updated = self._update(
                connection,
                "UPDATE backtest_runs SET status = 'canceled', finished_at = now() "
                "WHERE id = :id AND status IN ('queued', 'running') RETURNING id",
                {"id": run_id},
            )
        if updated:
            self._publish(run_id, {"status": "canceled"})

    def close(self) -> None:
        self._engine.dispose()
        if isinstance(self._publisher, RedisProgressPublisher):
            self._publisher.close()

    def _publish(self, run_id: UUID, message: dict[str, Any]) -> None:
        if self._publisher is not None:
            self._publisher.publish(run_id, message)

    def _verify(self, artifact: ArtifactFile) -> None:
        path = (self._root / artifact.path).resolve()
        if not path.is_relative_to(self._root) or not path.is_file():
            raise ArtifactError(f"artifact is missing: {artifact.kind}")
        if path.stat().st_size != artifact.size_bytes:
            raise ArtifactError(f"artifact size changed: {artifact.kind}")
        digest = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != artifact.content_hash:
            raise ArtifactError(f"artifact hash changed: {artifact.kind}")

    @staticmethod
    def _update(connection: Connection, statement: str, params: dict[str, Any]) -> bool:
        return connection.execute(text(statement), params).first() is not None


def sync_database_url(url: str) -> str:
    for prefix in ("postgresql+asyncpg://", "postgresql+psycopg2://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url
