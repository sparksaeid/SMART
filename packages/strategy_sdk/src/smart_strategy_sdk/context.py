"""Read-only context facade exposed to strategies."""

# shortcut: P3 re-exports the P2 engine contracts; invert this dependency when the SDK owns types.
from __future__ import annotations

from smart_engine.context import Context, LookAheadError

__all__ = ["Context", "LookAheadError"]
