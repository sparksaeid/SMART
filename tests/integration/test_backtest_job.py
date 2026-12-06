"""Backtest job progress, failure handling and engine execution."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from smart_engine.intents import Intent, Nothing
from smart_engine.types import Candle, SymbolSpec, Timeframe
from smart_worker.artifacts import ArtifactFile
from smart_worker.jobs.backtest import (
    BacktestJob,
    BacktestOutcome,
    EngineExecutor,
    backtest_task,
)

pytestmark = pytest.mark.integration

RUN_ID = uuid4()
NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)


class FakeRepository:
    def __init__(self) -> None:
        self.status = "queued"
        self.progress: list[int] = []
        self.finalized: tuple[dict[str, Any], dict[str, Any], str | None] | None = None
        self.failed: str | None = None

    def mark_running(self, run_id: Any) -> bool:
        del run_id
        self.status = "running"
        return True

    def update_progress(
        self,
        run_id: Any,
        percent: int,
        simulated_at: Any,
        equity: Any = None,
    ) -> None:
        del run_id, simulated_at, equity
        self.progress.append(percent)

    def finalize(
        self,
        run_id: Any,
        summary: dict[str, Any],
        artifacts: dict[str, Any],
        data_version: str | None,
    ) -> None:
        del run_id
        self.status = "done"
        self.finalized = (summary, artifacts, data_version)

    def mark_failed(self, run_id: Any, error: str) -> None:
        del run_id
        self.status = "failed"
        self.failed = error

    def mark_canceled(self, run_id: Any) -> None:
        del run_id
        self.status = "canceled"


class ScriptedExecutor:
    def __init__(self, reports: list[int], *, fail: bool = False) -> None:
        self.reports = reports
        self.fail = fail

    def run(self, snapshot: dict[str, Any], progress: Any) -> BacktestOutcome:
        del snapshot
        for value in self.reports:
            progress(value, NOW, None)
        if self.fail:
            raise RuntimeError("executor crash")
        return BacktestOutcome(
            {"net": "1"},
            {"trades": ArtifactFile("trades", "trades.parquet", 2, "sha256:" + "a" * 64)},
            "sha256:" + "a" * 64,
        )


def test_progress_is_monotonic_and_finalize_runs_once() -> None:
    repository = FakeRepository()
    outcome = BacktestJob(repository).run(
        RUN_ID,
        {},
        ScriptedExecutor([10, 50, 40, 100]),
    )

    assert repository.status == "done"
    assert repository.progress == [10, 50, 99]
    assert repository.finalized is not None
    assert repository.finalized[0] == outcome.summary
    assert repository.finalized[1] == outcome.artifacts


def test_executor_failure_marks_failed_and_never_done() -> None:
    repository = FakeRepository()
    with pytest.raises(RuntimeError, match="executor crash"):
        BacktestJob(repository).run(RUN_ID, {}, ScriptedExecutor([20], fail=True))

    assert repository.status == "failed"
    assert repository.failed == "executor crash"
    assert repository.finalized is None
    assert repository.progress == [20]


def spec() -> SymbolSpec:
    return SymbolSpec(
        symbol="EURUSD",
        digits=5,
        point=Decimal("0.00001"),
        contract_size=Decimal("100000"),
        min_lot=Decimal("0.01"),
        max_lot=Decimal("100"),
        lot_step=Decimal("0.01"),
        margin_rate=Decimal("0.01"),
    )


def candles() -> list[Candle]:
    return [
        Candle(
            symbol="EURUSD",
            timeframe=Timeframe.M15,
            open_time=NOW + timedelta(minutes=15 * index),
            open=Decimal("1.10000"),
            high=Decimal("1.10020"),
            low=Decimal("1.09980"),
            close=Decimal("1.10005"),
            tick_volume=10,
            spread=Decimal("0.00010"),
        )
        for index in range(3)
    ]


class Noop:
    def on_bar(self, context: Any) -> list[Intent]:
        del context
        return [Nothing()]


def test_engine_executor_reports_progress_and_final_summary() -> None:
    repository = FakeRepository()
    executor = EngineExecutor(
        strategy_factory=Noop,
        candles=candles(),
        spec=spec(),
    )

    outcome = BacktestJob(repository).run(
        RUN_ID,
        {"initial_balance": "1000", "data_version": "sha256:" + "b" * 64},
        executor,
    )

    assert repository.status == "done"
    assert repository.progress == [33, 66, 99]
    assert outcome.summary["final_balance"] == "1000"
    assert outcome.summary["orders"] == 0
    assert outcome.data_version == "sha256:" + "b" * 64


def test_arq_entrypoint_runs_the_job_in_a_thread() -> None:
    repository = FakeRepository()
    summary = asyncio.run(
        backtest_task(
            {
                "backtest_repository": repository,
                "backtest_executor": ScriptedExecutor([10]),
            },
            str(RUN_ID),
            {},
        )
    )

    assert summary == {"net": "1"}
    assert repository.status == "done"
