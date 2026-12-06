"""Smart parameter, schema and preset tests."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest
from pydantic import ValidationError
from smart_strategy_sdk import export_params_schema

VERSION_DIR = Path("packages/strategies/smart/v1_0_0")
EXPECTED_FIELDS = {
    "fast_ema",
    "slow_ema",
    "use_trend_filter",
    "trend_ema",
    "atr_period",
    "atr_multiplier",
    "tp_rr",
    "use_trailing",
    "trailing_atr_multiplier",
    "use_breakeven",
    "breakeven_trigger_rr",
    "direction",
    "max_spread_pips",
    "risk_percent",
}


def load_module(name: str, filename: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, VERSION_DIR / filename)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


params_module = load_module("smart_params", "params.py")
presets_module = load_module("smart_presets", "presets.py")
SmartParams = params_module.SmartParams


def test_defaults_validate_and_have_expected_values() -> None:
    params = SmartParams()
    assert params.fast_ema == 20
    assert params.slow_ema == 50
    assert params.atr_period == 14
    assert params.atr_multiplier == pytest.approx(2.0)
    assert params.tp_rr == pytest.approx(2.0)
    assert params.direction == "both"
    assert params.risk_percent == pytest.approx(1.0)


def test_period_constraints_are_enforced() -> None:
    with pytest.raises(ValidationError):
        SmartParams(fast_ema=50, slow_ema=50)
    with pytest.raises(ValidationError):
        SmartParams(fast_ema=60, slow_ema=50)
    with pytest.raises(ValidationError):
        SmartParams(use_trend_filter=True, slow_ema=50, trend_ema=50)


def test_schema_covers_every_field_in_both_languages() -> None:
    schema = export_params_schema(SmartParams, title="Smart")
    properties = schema["properties"]
    assert set(properties) == EXPECTED_FIELDS
    for field, prop in properties.items():
        assert prop["x-ui"] in {
            "number",
            "slider",
            "switch",
            "select",
            "segmented",
            "chips",
            "time_range",
            "text",
        }, field
        assert prop["x-i18n"]["en"]["title"]
        assert prop["x-i18n"]["fa"]["title"]
        assert prop["x-i18n"]["en"]["description"]
        assert prop["x-i18n"]["fa"]["description"]


def test_three_presets_merge_and_revalidate() -> None:
    assert presets_module.preset_names() == ("Conservative", "Balanced", "Aggressive")
    defaults = SmartParams()

    balanced = presets_module.apply_preset(defaults, "Balanced")
    assert isinstance(balanced, SmartParams)
    assert balanced == defaults

    conservative = presets_module.apply_preset(defaults, "Conservative")
    assert isinstance(conservative, SmartParams)
    assert conservative.fast_ema == 30
    assert conservative.slow_ema == 100
    assert conservative.atr_multiplier == pytest.approx(3.0)
    assert conservative.risk_percent == pytest.approx(0.5)

    aggressive = presets_module.apply_preset(defaults, "Aggressive")
    assert isinstance(aggressive, SmartParams)
    assert aggressive.fast_ema == 10
    assert aggressive.slow_ema == 30
    assert aggressive.use_trend_filter is False
    assert aggressive.atr_multiplier == pytest.approx(1.5)
    assert aggressive.risk_percent == pytest.approx(2.0)

    with pytest.raises(KeyError):
        presets_module.apply_preset(defaults, "Unknown")
