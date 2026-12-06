"""Public strategy authoring contract."""

from __future__ import annotations

from smart_strategy_sdk.context import Context, LookAheadError
from smart_strategy_sdk.intents import Close, Intent, Modify, ModifyPosition, Nothing, Open
from smart_strategy_sdk.params import StrategyParams
from smart_strategy_sdk.schema import SchemaError, export_params_schema
from smart_strategy_sdk.strategy import Strategy

__all__ = [
    "Close",
    "Context",
    "Intent",
    "LookAheadError",
    "Modify",
    "ModifyPosition",
    "Nothing",
    "Open",
    "SchemaError",
    "Strategy",
    "StrategyParams",
    "export_params_schema",
]

__version__ = "1.0.0"
