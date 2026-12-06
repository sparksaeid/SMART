"""Shared fixture helpers for the Smart golden run and its generator."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq
from smart_engine.events import EventType
from smart_engine.simulator import SimulationResult
from smart_engine.types import Candle, SymbolSpec, Timeframe
from smart_strategy_sdk import LoadedStrategy

ROOT = Path(__file__).resolve().parents[2]
SMART_DIR = ROOT / "packages/strategies/smart/v1_0_0"
GOLDEN_DIR = SMART_DIR / "golden"
CONTRACT_SIZE = Decimal("100000")


def spec() -> SymbolSpec:
    return SymbolSpec(
        symbol="EURUSD",
        digits=5,
        point=Decimal("0.00001"),
        contract_size=CONTRACT_SIZE,
        min_lot=Decimal("0.01"),
        max_lot=Decimal("100"),
        lot_step=Decimal("0.01"),
        margin_rate=Decimal("0.01"),
    )


def load_candles(path: Path | None = None) -> list[Candle]:
    table = pq.read_table(path or GOLDEN_DIR / "candles.parquet")
    candles: list[Candle] = []
    for row in table.to_pylist():
        candles.append(
            Candle(
                symbol=row["symbol"],
                timeframe=Timeframe(row["timeframe"]),
                open_time=datetime.fromisoformat(row["open_time"]),
                open=Decimal(row["open"]),
                high=Decimal(row["high"]),
                low=Decimal(row["low"]),
                close=Decimal(row["close"]),
                tick_volume=int(row["tick_volume"]),
                spread=Decimal(row["spread"]),
            )
        )
    return candles


def build_payload(
    loaded: LoadedStrategy,
    result: SimulationResult,
    bars: int,
) -> dict[str, Any]:
    return {
        "strategy_key": loaded.manifest.key,
        "strategy_version": loaded.manifest.version,
        "params": loaded.strategy.Params().model_dump(),
        "bars": bars,
        "final_balance": money(result.final.balance),
        "final_equity": money(result.final.equity),
        "event_count": len(result.events),
        "trades": _trades(result),
    }


def money(value: Decimal) -> str:
    if value == 0:
        value = Decimal(0)
    return f"{value:.5f}"


def _trades(result: SimulationResult) -> list[dict[str, str]]:
    statuses: dict[str, str] = {}
    entry: tuple[dict[str, Any], datetime] | None = None
    trades: list[dict[str, str]] = []
    for event in result.events:
        payload = event.payload
        if event.event_type is EventType.ORDER:
            statuses[str(payload["client_order_id"])] = str(payload["status"])
        elif event.event_type is EventType.FILL:
            status = statuses.get(str(payload["order_id"]), "")
            if status == "filled":
                entry = (dict(payload), event.occurred_at)
            elif status.startswith("exit_") and entry is not None:
                trades.append(_trade(entry, dict(payload), event.occurred_at, status[5:]))
                entry = None
    return trades


def _trade(
    entry: tuple[dict[str, Any], datetime],
    exit_payload: dict[str, Any],
    exit_time: datetime,
    reason: str,
) -> dict[str, str]:
    entry_payload, entry_time = entry
    side = str(entry_payload["side"])
    quantity = Decimal(entry_payload["quantity"])
    entry_price = Decimal(entry_payload["price"])
    exit_price = Decimal(exit_payload["price"])
    direction = Decimal(1) if side == "buy" else Decimal(-1)
    pnl = (exit_price - entry_price) * quantity * CONTRACT_SIZE * direction
    return {
        "side": side,
        "quantity": f"{quantity:.2f}",
        "entry_time": entry_time.isoformat(),
        "entry_price": money(entry_price),
        "exit_time": exit_time.isoformat(),
        "exit_price": money(exit_price),
        "exit_reason": reason,
        "pnl": money(pnl),
    }
