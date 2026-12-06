"""Incremental sync: idempotent writes, locks, retries and health."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, cast

import pytest
from smart_marketdata import FixtureProvider, MarketDataError, SymbolSpec, Timeframe
from smart_marketdata.provider import MarketDataProvider
from smart_marketdata.store import ParquetCandleStore
from smart_marketdata.types import Candle
from smart_worker.jobs.data_sync import DataSyncError, DataSyncJob, SyncLocked
from smart_worker.jobs.locks import MemoryLock

pytestmark = pytest.mark.integration

START = datetime(2026, 12, 6, 10, 0, tzinfo=UTC)
END = START + timedelta(minutes=45)
SYNC = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)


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


def bar(index: int) -> Candle:
    moment = START + timedelta(minutes=index)
    value = Decimal("1.10000") + Decimal(index) / 10000
    return Candle(
        symbol="EURUSD",
        timeframe=Timeframe.M15,
        open_time=moment,
        open=value,
        high=value + Decimal("0.00020"),
        low=value - Decimal("0.00020"),
        close=value + Decimal("0.00005"),
        tick_volume=10,
        spread=Decimal("0.00010"),
    )


def provider(indices: tuple[int, ...] = (0, 1, 2)) -> FixtureProvider:
    return FixtureProvider(
        candles={("EURUSD", Timeframe.M15): [bar(index) for index in indices]},
        specs={"EURUSD": spec()},
    )


def build(
    tmp_path: Path,
    source: MarketDataProvider,
    *,
    lock: MemoryLock | None = None,
    retries: int = 2,
) -> tuple[ParquetCandleStore, DataSyncJob]:
    store = ParquetCandleStore(tmp_path, broker="paper")
    job = DataSyncJob(
        provider=source,
        store=store,
        lock=lock or MemoryLock(),
        root=tmp_path,
        broker="paper",
        retries=retries,
        backoff=0,
        now=lambda: SYNC,
    )
    return store, job


async def test_sync_twice_writes_once_and_keeps_the_version(tmp_path: Path) -> None:
    store, job = build(tmp_path, provider())

    first = await job.run("eurusd", Timeframe.M15, START, END)
    second = await job.run("EURUSD", Timeframe.M15, START, END)

    assert first.written == 3
    assert first.total_rows == 3
    assert first.quality_flags == ()
    assert second.written == 0
    assert second.total_rows == 3
    assert second.data_version == first.data_version
    assert list(store.read("EURUSD", Timeframe.M15, START, END)) == [
        bar(0),
        bar(1),
        bar(2),
    ]
    manifest = json.loads(
        (tmp_path / "manifests" / "paper" / "EURUSD-M15.json").read_text(encoding="utf-8")
    )
    assert manifest["data_version"].startswith("sha256:")
    health = json.loads(
        (tmp_path / "health" / "paper" / "EURUSD-M15.json").read_text(encoding="utf-8")
    )
    assert health["status"] == "ok"
    assert health["rows"] == 3


async def test_an_existing_lock_blocks_the_run(tmp_path: Path) -> None:
    lock = MemoryLock()
    await lock.acquire("data-sync:paper:EURUSD:M15", 120)
    _, job = build(tmp_path, provider(), lock=lock)

    try:
        with pytest.raises(SyncLocked):
            await job.run("EURUSD", Timeframe.M15, START, END)
    finally:
        await lock.release("data-sync:paper:EURUSD:M15")


class FlakyProvider:
    def __init__(self, inner: FixtureProvider) -> None:
        self.inner = inner
        self.calls = 0

    async def get_candles(
        self,
        symbol: str,
        timeframe: Timeframe,
        start: datetime,
        end: datetime,
    ) -> list[Candle]:
        self.calls += 1
        if self.calls == 1:
            raise MarketDataError("transient")
        return await self.inner.get_candles(symbol, timeframe, start, end)

    async def get_symbol_spec(self, symbol: str) -> SymbolSpec:
        return await self.inner.get_symbol_spec(symbol)

    def stream_quotes(self, symbols: list[str]) -> Any:
        return self.inner.stream_quotes(symbols)


async def test_provider_errors_are_retried(tmp_path: Path) -> None:
    flaky = FlakyProvider(provider())
    _, job = build(tmp_path, cast(MarketDataProvider, flaky), retries=2)

    result = await job.run("EURUSD", Timeframe.M15, START, END)

    assert flaky.calls == 2
    assert result.attempts == 2
    assert result.written == 3


async def test_quality_flags_reach_health_and_manifest(tmp_path: Path) -> None:
    _, job = build(tmp_path, provider((0, 30)))

    result = await job.run("EURUSD", Timeframe.M15, START, END)

    assert "gap" in result.quality_flags
    health = json.loads(
        (tmp_path / "health" / "paper" / "EURUSD-M15.json").read_text(encoding="utf-8")
    )
    assert "gap" in health["quality_flags"]


async def test_corrupt_manifest_is_rejected(tmp_path: Path) -> None:
    _, job = build(tmp_path, provider())
    await job.run("EURUSD", Timeframe.M15, START, END)
    path = tmp_path / "manifests" / "paper" / "EURUSD-M15.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["data_version"] = "sha256:" + "0" * 64
    path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(DataSyncError):
        await job.run("EURUSD", Timeframe.M15, START, END)
