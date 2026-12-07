"""Safe/Standard/Aggressive presets and override clamping."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

from smart_risk.profile import ClampResult, RiskCaps, RiskProfile, SizingMode

SAFE = RiskProfile(
    sizing_mode=SizingMode.RISK_PERCENT,
    sizing_value=Decimal("0.5"),
    max_risk_per_trade_pct=Decimal("0.5"),
    max_total_open_risk_pct=Decimal("2"),
    max_positions=2,
    max_positions_per_symbol=1,
    max_lots=Decimal("0.5"),
    daily_loss_limit_pct=Decimal("2"),
    weekly_loss_limit_pct=Decimal("4"),
    max_drawdown_pct=Decimal("10"),
    max_trades_per_day=10,
    max_consecutive_losses=2,
    max_spread_pips=Decimal("2"),
    max_slippage_pips=Decimal("1"),
    min_free_margin_pct=Decimal("30"),
    margin_level_floor_pct=Decimal("200"),
    require_stop_loss=True,
    friday_flat=True,
    weekend_flat=True,
    preset="safe",
)

STANDARD = RiskProfile(preset="standard")

AGGRESSIVE = RiskProfile(
    sizing_mode=SizingMode.RISK_PERCENT,
    sizing_value=Decimal("2"),
    max_risk_per_trade_pct=Decimal("2"),
    max_total_open_risk_pct=Decimal("10"),
    max_positions=5,
    max_positions_per_symbol=2,
    max_lots=Decimal("2"),
    daily_loss_limit_pct=Decimal("10"),
    weekly_loss_limit_pct=Decimal("20"),
    max_drawdown_pct=Decimal("30"),
    max_trades_per_day=40,
    max_consecutive_losses=5,
    max_spread_pips=Decimal("5"),
    max_slippage_pips=Decimal("2"),
    min_free_margin_pct=Decimal("10"),
    margin_level_floor_pct=Decimal("120"),
    require_stop_loss=True,
    friday_flat=False,
    weekend_flat=True,
    preset="aggressive",
)

PRESETS: dict[str, RiskProfile] = {
    "safe": SAFE,
    "standard": STANDARD,
    "aggressive": AGGRESSIVE,
}


def preset(name: str) -> RiskProfile:
    try:
        return PRESETS[name]
    except KeyError as exc:
        raise ValueError(f"unknown risk preset: {name}") from exc


def apply_preset(
    name: str,
    caps: RiskCaps,
    **overrides: object,
) -> ClampResult:
    base = preset(name)
    values = {**overrides, "preset": name}
    try:
        profile = replace(base, **values)  # type: ignore[arg-type]
    except TypeError as exc:
        raise ValueError(f"unknown risk field in overrides: {exc}") from exc
    return profile.clamped(caps)
