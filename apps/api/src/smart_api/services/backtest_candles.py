"""Read and downsample stored candles for a finished run."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from math import ceil
from typing import Any

from smart_core.config import Settings
from smart_marketdata.store import CandleStoreError, ParquetCandleStore
from smart_marketdata.types import Candle, Timeframe


class CandleReadError(RuntimeError):
    """The run snapshot cannot be mapped to stored candles."""


@dataclass(frozen=True, slots=True)
class RunCandles:
    symbol: str
    timeframe: str
    candles: list[Candle]
    total_points: int
    stride: int


def read_run_candles(
    settings: Settings,
    snapshot: dict[str, Any],
    max_points: int,
) -> RunCandles:
    if max_points < 2:
        raise CandleReadError("max_points must be at least 2")
    try:
        symbol = str(snapshot["symbols"][0])
        timeframe = Timeframe(str(snapshot["timeframe"]))
        start = datetime.fromisoformat(str(snapshot["start"]))
        end = datetime.fromisoformat(str(snapshot["end"]))
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise CandleReadError("run snapshot has no usable candle range") from exc
    store = ParquetCandleStore(settings.data_dir / "candles", broker="paper")
    try:
        candles = list(store.read(symbol, timeframe, start, end))
    except (CandleStoreError, OSError, ValueError) as exc:
        raise CandleReadError("stored candles cannot be read") from exc
    if not candles:
        raise CandleReadError("no candles are stored for this run")
    stride = max(1, ceil(len(candles) / max_points))
    sampled = candles[::stride]
    if sampled[-1] is not candles[-1]:
        sampled.append(candles[-1])
    return RunCandles(
        symbol=symbol,
        timeframe=timeframe.value,
        candles=sampled,
        total_points=len(candles),
        stride=stride,
    )
