"""Exact Smart v1.0.0 golden run.

Updating `candles.parquet` or `trades.json` is a behaviour change: review the
diff and bump the Smart version before publishing (T-003-09).
"""

from __future__ import annotations

import json
from decimal import Decimal

from smart_engine.simulator import Simulator
from smart_strategy_sdk import load_strategy

from tests.golden.fixture import (
    GOLDEN_DIR,
    SMART_DIR,
    build_payload,
    load_candles,
    spec,
)


def test_smart_golden_matches_exactly() -> None:
    loaded = load_strategy(SMART_DIR)
    strategy = loaded.strategy(loaded.strategy.Params())
    candles = load_candles()
    result = Simulator(
        spec=spec(),
        strategy=strategy,
        candles=candles,
        initial_balance=Decimal("1000"),
    ).run()

    expected = json.loads((GOLDEN_DIR / "trades.json").read_text(encoding="utf-8"))
    actual = build_payload(loaded, result, len(candles))

    assert actual == expected
    assert expected["strategy_version"] == loaded.manifest.version
    assert len(expected["trades"]) >= 10
