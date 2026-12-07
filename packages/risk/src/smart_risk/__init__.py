"""Independent risk profile and presets."""

__version__ = "1.0.0"

from smart_risk.guard import RiskDecision, RiskGuard, RiskState
from smart_risk.presets import AGGRESSIVE, PRESETS, SAFE, STANDARD, apply_preset, preset
from smart_risk.profile import (
    ClampedField,
    ClampResult,
    Direction,
    LossAction,
    RiskCaps,
    RiskProfile,
    RiskProfileError,
    SizingMode,
)

__all__ = [
    "AGGRESSIVE",
    "PRESETS",
    "SAFE",
    "STANDARD",
    "ClampResult",
    "ClampedField",
    "Direction",
    "LossAction",
    "RiskCaps",
    "RiskDecision",
    "RiskGuard",
    "RiskProfile",
    "RiskProfileError",
    "RiskState",
    "SizingMode",
    "apply_preset",
    "preset",
]
