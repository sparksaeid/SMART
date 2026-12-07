"""Risk decision vocabulary and limit helpers shared by all modes."""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum

from smart_engine.types import SymbolSpec


class RiskAction(StrEnum):
    ACCEPT = "accept"
    MODIFY = "modify"
    REJECT = "reject"


class RiskReason(StrEnum):
    OK = "ok"
    SYMBOL_NOT_ALLOWED = "symbol_not_allowed"
    SYMBOL_BLOCKED = "symbol_blocked"
    DIRECTION_NOT_ALLOWED = "direction_not_allowed"
    STOP_REQUIRED = "stop_required"
    STOP_TOO_TIGHT = "stop_too_tight"
    STOP_TOO_WIDE = "stop_too_wide"
    SPREAD_TOO_HIGH = "spread_too_high"
    SLIPPAGE_TOO_HIGH = "slippage_too_high"
    POSITION_LIMIT = "position_limit"
    SYMBOL_POSITION_LIMIT = "symbol_position_limit"
    LOT_LIMIT = "lot_limit"
    BELOW_MIN_LOT = "below_min_lot"
    RISK_PER_TRADE = "risk_per_trade"
    TOTAL_RISK = "total_risk"
    DAILY_LOSS = "daily_loss"
    WEEKLY_LOSS = "weekly_loss"
    DRAWDOWN = "drawdown"
    TRADES_PER_DAY = "trades_per_day"
    CONSECUTIVE_LOSSES = "consecutive_losses"
    FREE_MARGIN = "free_margin"
    MARGIN_LEVEL = "margin_level"
    FRIDAY_FLAT = "friday_flat"
    WEEKEND_FLAT = "weekend_flat"


def pip_distance(price: Decimal, stop_loss: Decimal, spec: SymbolSpec) -> Decimal:
    """Distance in pips where one pip is ten points (broker convention)."""
    return abs(price - stop_loss) / (spec.point * Decimal(10))
