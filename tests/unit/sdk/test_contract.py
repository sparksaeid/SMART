"""Strategy SDK contract tests."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any, ClassVar

import pytest
from pydantic import Field
from smart_strategy_sdk import (
    Context,
    Intent,
    Nothing,
    Strategy,
    StrategyParams,
)


class DummyParams(StrategyParams):
    fast: int = Field(default=10, ge=2)
    slow: int = Field(default=20, ge=3)


class DummyStrategy(Strategy):
    key = "dummy"
    version = "1.0.0"
    Params = DummyParams
    timeframes: ClassVar[list[str]] = ["M15", "H1"]
    warmup_bars = 50

    def on_bar(self, ctx: Context) -> list[Intent]:
        del ctx
        return [Nothing()]


class StatefulStrategy(DummyStrategy):
    def __init__(self, params: DummyParams) -> None:
        super().__init__(params)
        self.count = 0

    def get_state(self) -> dict[str, Any]:
        return {"state_version": self.state_version, "count": self.count}

    def set_state(self, state: dict[str, Any]) -> None:
        super().set_state(state)
        self.count = int(state["count"])


BANNED_MODULES = {
    "aiohttp",
    "asyncio",
    "httpx",
    "logging",
    "os",
    "pathlib",
    "redis",
    "requests",
    "socket",
    "sqlalchemy",
    "sys",
    "urllib",
}


HOST_MODULES = {"loader.py"}  # host-side I/O; strategies never import it


def test_dummy_strategy_implements_the_contract() -> None:
    strategy = DummyStrategy(DummyParams())
    assert strategy.key == "dummy"
    params = strategy.params
    assert isinstance(params, DummyParams)
    assert params.fast == 10
    assert strategy.warmup_bars == 50
    assert strategy.migrate_params("0.9.0", {"fast": 5}) == {"fast": 5}
    assert strategy.on_tick(None) == []  # type: ignore[arg-type]

    intents = strategy.on_bar(None)  # type: ignore[arg-type]
    assert len(intents) == 1
    assert isinstance(intents[0], Nothing)


def test_params_type_is_enforced() -> None:
    with pytest.raises(TypeError):
        DummyStrategy(StrategyParams())


def test_state_round_trip_and_version_guard() -> None:
    strategy = StatefulStrategy(DummyParams())
    strategy.count = 3
    state = strategy.get_state()
    assert state == {"state_version": 1, "count": 3}

    restored = StatefulStrategy(DummyParams())
    restored.set_state(state)
    assert restored.count == 3

    with pytest.raises(ValueError):
        restored.set_state({"state_version": 99, "count": 3})


def test_sdk_has_no_io_imports() -> None:
    source_root = Path("packages/strategy_sdk/src/smart_strategy_sdk")
    for path in source_root.glob("*.py"):
        if path.name in HOST_MODULES:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                roots = {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                roots = {node.module.split(".")[0]}
            else:
                continue
            assert not roots & BANNED_MODULES, f"{path.name} imports {roots & BANNED_MODULES}"
