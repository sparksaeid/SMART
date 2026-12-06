"""Backtest orchestration with monotonic progress and guarded finalize."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Protocol, cast
from uuid import UUID

from smart_engine.simulator import Simulator
from smart_engine.types import AccountSnapshot, Candle, SymbolSpec

from smart_worker.artifacts import ArtifactFile


class BacktestJobError(RuntimeError):
    """The run cannot be executed."""


class BacktestCanceled(RuntimeError):
    """The run was canceled before completion."""


class Cancellation(Protocol):
    def is_canceled(self, run_id: UUID) -> bool: ...


class MemoryCancellation:
    def __init__(self) -> None:
        self._canceled: set[UUID] = set()

    def cancel(self, run_id: UUID) -> None:
        self._canceled.add(run_id)

    def is_canceled(self, run_id: UUID) -> bool:
        return run_id in self._canceled


class RedisCancellation:
    def __init__(self, redis: Any) -> None:
        self._redis = redis

    @staticmethod
    def key(run_id: UUID) -> str:
        return f"backtest:cancel:{run_id}"

    def is_canceled(self, run_id: UUID) -> bool:
        return bool(self._redis.exists(self.key(run_id)))


@dataclass(frozen=True, slots=True)
class BacktestOutcome:
    summary: dict[str, Any]
    artifacts: dict[str, ArtifactFile]
    data_version: str | None = None


class BacktestRepository(Protocol):
    def mark_running(self, run_id: UUID) -> bool: ...

    def update_progress(
        self,
        run_id: UUID,
        percent: int,
        simulated_at: datetime | None,
        equity: Decimal | None = None,
    ) -> None: ...

    def finalize(
        self,
        run_id: UUID,
        summary: dict[str, Any],
        artifacts: dict[str, ArtifactFile],
        data_version: str | None,
    ) -> None: ...

    def mark_failed(self, run_id: UUID, error: str) -> None: ...

    def mark_canceled(self, run_id: UUID) -> None: ...


ProgressCallback = Callable[[int, datetime | None, Decimal | None], None]


class BacktestExecutor(Protocol):
    def run(
        self,
        snapshot: dict[str, Any],
        progress: ProgressCallback,
    ) -> BacktestOutcome: ...


class ProgressTracker:
    """Clamp progress to an increasing 0..99 range."""

    def __init__(self, repository: BacktestRepository, run_id: UUID) -> None:
        self._repository = repository
        self._run_id = run_id
        self._last = -1

    def report(
        self,
        percent: int,
        simulated_at: datetime | None = None,
        equity: Decimal | None = None,
    ) -> None:
        value = max(0, min(99, int(percent)))
        if value <= self._last:
            return
        self._last = value
        self._repository.update_progress(self._run_id, value, simulated_at, equity)


class BacktestJob:
    def __init__(
        self,
        repository: BacktestRepository,
        cancellation: Cancellation | None = None,
    ) -> None:
        self._repository = repository
        self._cancellation = cancellation

    def run(
        self,
        run_id: UUID,
        snapshot: dict[str, Any],
        executor: BacktestExecutor,
    ) -> BacktestOutcome:
        if not self._repository.mark_running(run_id):
            raise BacktestJobError("run is not queued")
        if self._cancellation is not None and self._cancellation.is_canceled(run_id):
            self._repository.mark_canceled(run_id)
            raise BacktestCanceled("run canceled")
        tracker = ProgressTracker(self._repository, run_id)
        try:
            outcome = executor.run(snapshot, tracker.report)
            self._repository.finalize(
                run_id,
                outcome.summary,
                outcome.artifacts,
                outcome.data_version,
            )
            return outcome
        except BacktestCanceled:
            self._repository.mark_canceled(run_id)
            raise
        except Exception as exc:
            self._repository.mark_failed(run_id, str(exc))
            raise


class EngineExecutor:
    """Run the deterministic engine and report progress as bars close."""

    def __init__(
        self,
        *,
        strategy_factory: Callable[[], Any],
        candles: Sequence[Candle],
        spec: SymbolSpec,
        initial_balance: Decimal | int | str = Decimal("1000"),
        cancel: Callable[[], bool] | None = None,
    ) -> None:
        if not candles:
            raise BacktestJobError("backtest requires at least one candle")
        self._strategy_factory = strategy_factory
        self._candles = tuple(candles)
        self._spec = spec
        self._initial_balance = initial_balance
        self._cancel = cancel

    def run(
        self,
        snapshot: dict[str, Any],
        progress: ProgressCallback,
    ) -> BacktestOutcome:
        inner = self._strategy_factory()
        strategy = guard_cancel(inner, self._cancel)
        balance = Decimal(str(snapshot.get("initial_balance", self._initial_balance)))
        result = Simulator(
            spec=self._spec,
            strategy=strategy,
            candles=self._candles,
            initial_balance=balance,
            on_bar=progress_reporter(len(self._candles), progress),
        ).run()
        summary = {
            "final_balance": str(result.final.balance),
            "final_equity": str(result.final.equity),
            "orders": len(result.orders),
            "events": len(result.events),
        }
        return BacktestOutcome(
            summary=summary,
            artifacts={},
            data_version=snapshot.get("data_version"),
        )


def guard_cancel(inner: Any, cancel: Callable[[], bool] | None) -> Any:
    if cancel is None:
        return inner
    check = cancel

    class CancelGuard:
        def on_bar(self, context: Any) -> list[Any]:
            if check():
                raise BacktestCanceled("run canceled")
            return cast(list[Any], inner.on_bar(context))

    return CancelGuard()


def progress_reporter(
    total: int,
    progress: ProgressCallback,
) -> Callable[[AccountSnapshot, datetime], None]:
    step = max(1, total // 20)
    count = 0

    def on_bar(snapshot: AccountSnapshot, at: datetime) -> None:
        nonlocal count
        count += 1
        if count % step == 0 or count == total:
            progress(min(99, int(count * 100 / total)), at, snapshot.equity)

    return on_bar


async def backtest_task(
    context: dict[str, Any],
    run_id: str,
    snapshot: dict[str, Any],
) -> dict[str, Any]:
    """arq-compatible entrypoint; the worker injects repository and executor."""
    job = BacktestJob(context["backtest_repository"])
    outcome = await asyncio.to_thread(
        job.run,
        UUID(run_id),
        snapshot,
        context["backtest_executor"],
    )
    return outcome.summary
