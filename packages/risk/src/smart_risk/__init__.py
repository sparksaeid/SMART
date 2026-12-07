"""Independent risk profile and presets."""

__version__ = "1.0.0"

from smart_risk.gates import CompositeEntryGate, context_state, with_quantity
from smart_risk.guard import RiskDecision, RiskGuard, RiskState
from smart_risk.limits import RiskAction, RiskReason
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
from smart_risk.reasons import risk_message

__all__ = [
    "AGGRESSIVE",
    "PRESETS",
    "SAFE",
    "STANDARD",
    "ClampResult",
    "ClampedField",
    "CompositeEntryGate",
    "Direction",
    "LossAction",
    "RiskAction",
    "RiskCaps",
    "RiskDecision",
    "RiskGuard",
    "RiskProfile",
    "RiskProfileError",
    "RiskReason",
    "RiskState",
    "SizingMode",
    "apply_preset",
    "context_state",
    "preset",
    "risk_message",
    "with_quantity",
]
