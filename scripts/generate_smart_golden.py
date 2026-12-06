"""Generate the Smart v1.0.0 golden candles and expected trades.

Run from the repository root after updating the manifest hash:

    uv run python scripts/generate_smart_golden.py

Changing this fixture or the expected trades is a behaviour change: review the
diff and bump the Smart version before publishing (T-003-09).
"""

from __future__ import annotations

import json
import math
import random
import sys
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from smart_engine.simulator import Simulator
from smart_engine.types import Candle, Timeframe
from smart_strategy_sdk import load_strategy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.golden.fixture import (  # noqa: E402
    GOLDEN_DIR,
    SMART_DIR,
    build_payload,
    spec,
)

BARS = 600
POINT = Decimal("0.00001")
START = datetime(2025, 1, 1, tzinfo=UTC)


def _round(value: Decimal) -> Decimal:
    return value.quantize(POINT)


def make_candles() -> list[Candle]:
    rng = random.Random(11)  # noqa: S311 - deterministic fixture, not cryptography
    price = Decimal("1.10000")
    candles: list[Candle] = []
    for index in range(BARS):
        phase = 2 * math.pi * index / BARS
        base = Decimal("1.10000") + Decimal(str(0.01200 * math.sin(phase)))
        swing = Decimal(str(0.00600 * math.sin(2 * math.pi * index / 40)))
        noise = Decimal(str(rng.uniform(-0.00010, 0.00010)))
        open_ = price
        close = base + swing + noise
        wick = Decimal(str(rng.uniform(0.00010, 0.00045)))
        high = max(open_, close) + wick
        low = max(Decimal("0.40000"), min(open_, close) - wick)
        open_, high, low, close = (_round(item) for item in (open_, high, low, close))
        high = max(high, open_, close)
        low = min(low, open_, close)
        candles.append(
            Candle(
                symbol="EURUSD",
                timeframe=Timeframe.M15,
                open_time=START + timedelta(minutes=15 * index),
                open=open_,
                high=high,
                low=low,
                close=close,
                tick_volume=100 + index % 37,
                spread=Decimal("0.00010"),
            )
        )
        price = close
    return candles


def write_candles(candles: list[Candle]) -> None:
    rows = [
        {
            "symbol": candle.symbol,
            "timeframe": candle.timeframe.value,
            "open_time": candle.open_time.isoformat(),
            "open": str(candle.open),
            "high": str(candle.high),
            "low": str(candle.low),
            "close": str(candle.close),
            "tick_volume": candle.tick_volume,
            "spread": str(candle.spread),
        }
        for candle in candles
    ]
    table = pa.Table.from_pylist(rows)
    pq.write_table(table, GOLDEN_DIR / "candles.parquet", compression="zstd")


def main() -> None:
    loaded = load_strategy(SMART_DIR)
    strategy = loaded.strategy(loaded.strategy.Params())
    candles = make_candles()
    GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
    write_candles(candles)
    result = Simulator(
        spec=spec(),
        strategy=strategy,
        candles=candles,
        initial_balance=Decimal("1000"),
    ).run()
    payload = build_payload(loaded, result, len(candles))
    (GOLDEN_DIR / "trades.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(
        f"wrote {len(candles)} candles and {len(payload['trades'])} trades; "
        f"final balance {payload['final_balance']}"
    )


if __name__ == "__main__":
    main()
