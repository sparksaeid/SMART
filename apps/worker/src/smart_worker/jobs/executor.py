"""Build and run the real strategy over stored candles."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict
from smart_core.config import Settings
from smart_engine.gates import EntryGate, GateDecision
from smart_engine.intents import Open
from smart_engine.simulator import Simulator
from smart_engine.types import Candle, SymbolSpec
from smart_engine.types import Timeframe as EngineTimeframe
from smart_marketdata.specs import paper_spec
from smart_marketdata.store import ParquetCandleStore
from smart_marketdata.types import Candle as MarketCandle
from smart_marketdata.types import SymbolSpec as MarketSymbolSpec
from smart_marketdata.types import Timeframe as MarketTimeframe
from smart_strategy_sdk import load_strategy

from smart_worker.artifacts import ArtifactWriter
from smart_worker.jobs.backtest import (
    BacktestOutcome,
    ProgressCallback,
    guard_cancel,
    progress_reporter,
)
from smart_worker.jobs.repository import DatabaseBacktestRepository, WorkerRun
from smart_worker.jobs.trades import build_equity, compute_summary, extract_trades


class ExecutionError(RuntimeError):
    """The snapshot cannot be executed with the available strategy or data."""


class _StrategySnapshot(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    strategy_key: str
    version: str
    params: dict[str, Any]


class WorkerSnapshot(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    strategy: _StrategySnapshot
    symbols: list[str]
    timeframe: EngineTimeframe
    start: datetime
    end: datetime
    initial_balance: Decimal


def build_executor(
    run: WorkerRun,
    repository: DatabaseBacktestRepository,
    settings: Settings,
    *,
    cancel: Callable[[], bool] | None = None,
) -> StrategyExecutor:
    snapshot = WorkerSnapshot.model_validate(run.snapshot)
    if len(snapshot.symbols) != 1:
        raise ExecutionError("v1 executes one symbol per backtest")
    expected_hash = repository.strategy_hash(
        snapshot.strategy.strategy_key, snapshot.strategy.version
    )
    if expected_hash is None:
        raise ExecutionError("published strategy version not found")
    return StrategyExecutor(
        run_id=run.run_id,
        snapshot=snapshot,
        expected_hash=expected_hash,
        data_version=run.data_version,
        strategies_root=settings.strategies_dir,
        candles_root=settings.data_dir / "candles",
        artifacts_root=settings.data_dir / "artifacts",
        cancel=cancel,
    )


class StrategyExecutor:
    def __init__(
        self,
        *,
        run_id: Any,
        snapshot: WorkerSnapshot,
        expected_hash: str,
        data_version: str | None,
        strategies_root: Path,
        candles_root: Path,
        artifacts_root: Path,
        cancel: Callable[[], bool] | None = None,
        broker: str = "paper",
        entry_gate: EntryGate | None = None,
        on_gate: Callable[[Open, GateDecision], None] | None = None,
    ) -> None:
        self._run_id = run_id
        self._snapshot = snapshot
        self._expected_hash = expected_hash
        self._data_version = data_version
        self._strategies_root = Path(strategies_root)
        self._candles_root = Path(candles_root)
        self._artifacts_root = Path(artifacts_root)
        self._cancel = cancel
        self._broker = broker
        self._entry_gate = entry_gate
        self._on_gate = on_gate

    def run(
        self,
        snapshot: dict[str, Any],
        progress: ProgressCallback,
    ) -> BacktestOutcome:
        del snapshot
        symbol = self._snapshot.symbols[0]
        strategy = self._load_strategy()
        candles = self._load_candles(symbol)
        spec = _engine_spec(paper_spec(symbol))
        strategy = guard_cancel(strategy, self._cancel)
        result = Simulator(
            spec=spec,
            strategy=strategy,
            candles=candles,
            initial_balance=self._snapshot.initial_balance,
            on_bar=progress_reporter(len(candles), progress),
            entry_gate=self._entry_gate,
            on_gate=self._on_gate,
        ).run()
        trades = extract_trades(result, spec)
        equity = build_equity(
            result,
            candles,
            self._snapshot.initial_balance,
            spec,
        )
        summary = compute_summary(
            result,
            trades,
            equity,
            self._snapshot.initial_balance,
            symbol=symbol,
            timeframe=self._snapshot.timeframe.value,
            bars=len(candles),
        )
        writer = ArtifactWriter(self._artifacts_root, self._run_id)
        artifacts = writer.write(equity, trades, summary)
        writer.verify()
        return BacktestOutcome(
            summary=summary,
            artifacts=artifacts,
            data_version=self._data_version,
        )

    def _load_strategy(self) -> Any:
        key = self._snapshot.strategy.strategy_key
        version = self._snapshot.strategy.version
        directory = self._strategies_root / key / f"v{version.replace('.', '_')}"
        try:
            loaded = load_strategy(directory)
        except Exception as exc:
            raise ExecutionError(f"strategy cannot be loaded: {key} {version}") from exc
        if loaded.manifest.content_hash != self._expected_hash:
            raise ExecutionError("strategy content hash does not match the catalog")
        try:
            return loaded.strategy(loaded.strategy.Params(**self._snapshot.strategy.params))
        except Exception as exc:
            raise ExecutionError("strategy parameters are invalid") from exc

    def _load_candles(self, symbol: str) -> list[Candle]:
        store = ParquetCandleStore(self._candles_root, broker=self._broker)
        timeframe = MarketTimeframe(self._snapshot.timeframe.value)
        market = list(store.read(symbol, timeframe, self._snapshot.start, self._snapshot.end))
        if not market:
            raise ExecutionError(f"no candles stored for {symbol}")
        return [_engine_candle(candle) for candle in market]


def _engine_candle(candle: MarketCandle) -> Candle:
    return Candle(
        symbol=candle.symbol,
        timeframe=EngineTimeframe(candle.timeframe.value),
        open_time=candle.open_time,
        open=candle.open,
        high=candle.high,
        low=candle.low,
        close=candle.close,
        tick_volume=candle.tick_volume,
        spread=candle.spread,
    )


def _engine_spec(spec: MarketSymbolSpec) -> SymbolSpec:
    return SymbolSpec(
        symbol=spec.symbol,
        digits=spec.digits,
        point=spec.point,
        contract_size=spec.contract_size,
        min_lot=spec.min_lot,
        max_lot=spec.max_lot,
        lot_step=spec.lot_step,
        margin_rate=spec.margin_rate,
        currency=spec.currency,
        commission_per_lot=spec.commission_per_lot,
        swap_long=spec.swap_long,
        swap_short=spec.swap_short,
    )
