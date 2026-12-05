"""Pure strategy contract; I/O is never available inside a strategy."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, ClassVar

from pydantic import BaseModel

from smart_strategy_sdk.context import Context
from smart_strategy_sdk.intents import Intent


class Strategy(ABC):
    key: ClassVar[str]
    version: ClassVar[str]
    Params: ClassVar[type[BaseModel]]
    timeframes: ClassVar[list[str]]
    warmup_bars: ClassVar[int]
    symbols_hint: ClassVar[list[str] | None] = None
    state_version: ClassVar[int] = 1

    def __init__(self, params: BaseModel) -> None:
        if not isinstance(params, self.Params):
            raise TypeError(f"{self.key} requires {self.Params.__name__}")
        self.params = params

    @abstractmethod
    def on_bar(self, ctx: Context) -> list[Intent]:
        """Return intents for a closed bar; must be pure and causal."""

    def on_tick(self, ctx: Context) -> list[Intent]:
        return []

    @staticmethod
    def migrate_params(old_version: str, old: dict[str, Any]) -> dict[str, Any]:
        del old_version
        return dict(old)

    def get_state(self) -> dict[str, Any]:
        return {"state_version": self.state_version}

    def set_state(self, state: dict[str, Any]) -> None:
        if state.get("state_version") != self.state_version:
            raise ValueError("unsupported strategy state version")
