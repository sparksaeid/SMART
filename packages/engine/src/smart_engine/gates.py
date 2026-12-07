"""Execution barrier contracts shared by backtest, paper and live runners."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from smart_engine.context import Context
from smart_engine.intents import Open


@dataclass(frozen=True, slots=True)
class GateDecision:
    allowed: bool
    reason: str = ""
    quantity: Decimal | None = None


class EntryGate(Protocol):
    def evaluate(self, intent: Open, context: Context) -> GateDecision: ...
