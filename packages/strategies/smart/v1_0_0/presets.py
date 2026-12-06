"""Smart v1.0.0 presets; partial values merged over defaults."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

PRESETS: dict[str, dict[str, Any]] = {
    "Conservative": {
        "fast_ema": 30,
        "slow_ema": 100,
        "use_trend_filter": True,
        "trend_ema": 200,
        "atr_multiplier": 3.0,
        "tp_rr": 2.5,
        "trailing_atr_multiplier": 2.0,
        "breakeven_trigger_rr": 1.5,
        "max_spread_pips": 1.5,
        "risk_percent": 0.5,
    },
    "Balanced": {},
    "Aggressive": {
        "fast_ema": 10,
        "slow_ema": 30,
        "use_trend_filter": False,
        "trend_ema": 100,
        "atr_period": 10,
        "atr_multiplier": 1.5,
        "tp_rr": 1.5,
        "trailing_atr_multiplier": 1.0,
        "breakeven_trigger_rr": 0.5,
        "max_spread_pips": 3.0,
        "risk_percent": 2.0,
    },
}


def preset_names() -> tuple[str, ...]:
    return tuple(PRESETS)


def apply_preset(params: BaseModel, name: str) -> BaseModel:
    if name not in PRESETS:
        raise KeyError(f"unknown preset: {name}")
    model = type(params)
    merged = {**model().model_dump(), **PRESETS[name]}
    return model.model_validate(merged)
