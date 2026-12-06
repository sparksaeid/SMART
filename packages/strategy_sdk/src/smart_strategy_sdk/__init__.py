"""Public strategy authoring contract."""

from __future__ import annotations

from smart_strategy_sdk.context import Context, LookAheadError
from smart_strategy_sdk.intents import Close, Intent, Modify, ModifyPosition, Nothing, Open
from smart_strategy_sdk.loader import (
    LoadedStrategy,
    StrategyHashError,
    StrategyLoadError,
    StrategyManifest,
    StrategyManifestError,
    compute_content_hash,
    load_strategy,
)
from smart_strategy_sdk.params import StrategyParams
from smart_strategy_sdk.schema import SchemaError, export_params_schema
from smart_strategy_sdk.strategy import Strategy

__all__ = [
    "Close",
    "Context",
    "Intent",
    "LoadedStrategy",
    "LookAheadError",
    "Modify",
    "ModifyPosition",
    "Nothing",
    "Open",
    "SchemaError",
    "Strategy",
    "StrategyHashError",
    "StrategyLoadError",
    "StrategyManifest",
    "StrategyManifestError",
    "StrategyParams",
    "compute_content_hash",
    "export_params_schema",
    "load_strategy",
]

__version__ = "1.0.0"
