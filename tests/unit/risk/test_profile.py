"""Risk profile validation, presets and hard-cap clamping."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import pytest
from smart_risk import (
    AGGRESSIVE,
    PRESETS,
    SAFE,
    STANDARD,
    Direction,
    LossAction,
    RiskCaps,
    RiskProfile,
    RiskProfileError,
    SizingMode,
    apply_preset,
    preset,
)

CAPS = RiskCaps()


def profile(**overrides: object) -> RiskProfile:
    return replace(STANDARD, **overrides)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("sizing_value", Decimal("0")),
        ("max_risk_per_trade_pct", Decimal("0")),
        ("max_total_open_risk_pct", Decimal("101")),
        ("max_positions", 0),
        ("max_positions_per_symbol", 0),
        ("max_positions_per_symbol", 4),
        ("max_lots", Decimal("0")),
        ("daily_loss_limit_pct", Decimal("0")),
        ("weekly_loss_limit_pct", Decimal("101")),
        ("max_drawdown_pct", Decimal("101")),
        ("max_trades_per_day", 0),
        ("max_consecutive_losses", 0),
        ("max_spread_pips", Decimal("-1")),
        ("max_slippage_pips", Decimal("-1")),
        ("min_stop_loss_pips", Decimal("-1")),
        ("max_stop_loss_pips", Decimal("0")),
        ("min_free_margin_pct", Decimal("101")),
        ("margin_level_floor_pct", Decimal("99")),
    ],
)
def test_every_numeric_bound_is_validated(field: str, value: object) -> None:
    with pytest.raises(RiskProfileError) as caught:
        profile(**{field: value})
    assert caught.value.field == field


def test_cross_field_rules_and_enum_parsing() -> None:
    with pytest.raises(RiskProfileError, match="at least daily"):
        profile(daily_loss_limit_pct=Decimal("8"), weekly_loss_limit_pct=Decimal("7"))
    with pytest.raises(RiskProfileError, match="at least max_risk"):
        profile(
            max_risk_per_trade_pct=Decimal("4"),
            max_total_open_risk_pct=Decimal("3"),
        )
    with pytest.raises(RiskProfileError, match="positive and at least the minimum"):
        profile(min_stop_loss_pips=Decimal("20"), max_stop_loss_pips=Decimal("10"))
    with pytest.raises(RiskProfileError, match="both allowed and blocked"):
        profile(allowed_symbols=("EURUSD",), blocked_symbols=("eurusd",))
    with pytest.raises(RiskProfileError, match="max_lots"):
        profile(sizing_mode=SizingMode.FIXED_LOTS, sizing_value=Decimal("2"))

    parsed = RiskProfile.from_dict(
        {
            **STANDARD.to_dict(),
            "allowed_direction": "long",
            "loss_action": "stop",
            "allowed_symbols": ["eurusd", "GBPUSD"],
        }
    )
    assert parsed.allowed_direction is Direction.LONG
    assert parsed.loss_action is LossAction.STOP
    assert parsed.allowed_symbols == ("EURUSD", "GBPUSD")


def test_presets_are_ordered_and_round_trip() -> None:
    assert SAFE.max_risk_per_trade_pct < STANDARD.max_risk_per_trade_pct
    assert STANDARD.max_risk_per_trade_pct < AGGRESSIVE.max_risk_per_trade_pct
    assert set(PRESETS) == {"safe", "standard", "aggressive"}
    assert preset("safe") is SAFE
    with pytest.raises(ValueError, match="unknown risk preset"):
        preset("yolo")

    for item in PRESETS.values():
        assert RiskProfile.from_dict(item.to_dict()) == item


def test_clamp_uses_platform_caps_and_reports_each_change() -> None:
    result = profile(
        max_risk_per_trade_pct=Decimal("7"),
        max_total_open_risk_pct=Decimal("20"),
        max_positions=50,
        max_positions_per_symbol=9,
        max_lots=Decimal("9"),
        daily_loss_limit_pct=Decimal("50"),
        weekly_loss_limit_pct=Decimal("60"),
        max_trades_per_day=500,
        min_free_margin_pct=Decimal("5"),
        margin_level_floor_pct=Decimal("100"),
    ).clamped(CAPS)

    assert result.profile.max_risk_per_trade_pct == CAPS.max_risk_per_trade_pct
    assert result.profile.max_positions == CAPS.max_positions
    assert result.profile.max_positions_per_symbol == CAPS.max_positions_per_symbol
    assert result.profile.min_free_margin_pct == CAPS.min_free_margin_pct
    assert result.profile.margin_level_floor_pct == CAPS.margin_level_floor_pct
    assert result.profile.max_trades_per_day == CAPS.max_trades_per_day
    changed = {item.field for item in result.clamped}
    assert {
        "max_risk_per_trade_pct",
        "max_total_open_risk_pct",
        "max_positions",
        "max_positions_per_symbol",
        "max_lots",
        "daily_loss_limit_pct",
        "max_trades_per_day",
        "min_free_margin_pct",
        "margin_level_floor_pct",
    } <= changed


def test_apply_preset_merges_overrides_then_clamps() -> None:
    result = apply_preset(
        "aggressive",
        CAPS,
        max_risk_per_trade_pct=Decimal("7"),
        max_positions=50,
    )

    assert result.profile.preset == "aggressive"
    assert result.profile.max_risk_per_trade_pct == CAPS.max_risk_per_trade_pct
    assert result.profile.max_positions == CAPS.max_positions
    assert {item.field for item in result.clamped} == {
        "max_risk_per_trade_pct",
        "max_positions",
    }


def test_clamp_keeps_a_valid_profile_unchanged() -> None:
    result = STANDARD.clamped(CAPS)

    assert result.profile == STANDARD
    assert result.clamped == ()
