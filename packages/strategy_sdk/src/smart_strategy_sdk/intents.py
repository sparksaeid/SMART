"""Closed intent union exposed to strategies."""

# shortcut: P3 re-exports the P2 engine contracts; invert this dependency when the SDK owns types.
from __future__ import annotations

from smart_engine.intents import Close, Intent, Modify, ModifyPosition, Nothing, Open

__all__ = ["Close", "Intent", "Modify", "ModifyPosition", "Nothing", "Open"]
