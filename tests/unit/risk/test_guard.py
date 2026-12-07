"""Risk Guard boundary tests with explicit effective values."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import pytest
from smart_engine.intents import Close, Open
from smart_engine.types import Side, SymbolSpec
from smart_risk import RiskGuard, RiskProfile, SizingMode
from smart_risk.guard import RiskDecision, RiskState
from smart_risk.limits import RiskAction, RiskReason
from smart_risk.presets import STANDARD

PRICE = Decimal("1.1000")
SL = Decimal("1.0990")


def spec() -> SymbolSpec:
    return SymbolSpec(
        symbol="EURUSD",
        digits=5,
        point=Decimal("0.00001"),
        contract_size=Decimal("100000"),
        min_lot=Decimal("0.01"),
        max_lot=Decimal("100"),
        lot_step=Decimal("0.01"),
        margin_rate=Decimal("0.01"),
    )


def open_intent(quantity: str = "0.10", stop_loss: Decimal | None = SL) -> Open:
    return Open(symbol="EURUSD", side=Side.BUY, quantity=Decimal(quantity), stop_loss=stop_loss)


def fixed_profile(**overrides: object) -> RiskProfile:
    base = replace(
        STANDARD,
        sizing_mode=SizingMode.FIXED_LOTS,
        sizing_value=Decimal("0.10"),
    )
    return replace(base, **overrides)  # type: ignore[arg-type]


def check(
    profile: RiskProfile,
    intent: Open | None = None,
    state: RiskState | None = None,
    price: Decimal = PRICE,
) -> RiskDecision:
    return RiskGuard(profile).check(
        intent or open_intent(), spec(), state or RiskState(), price=price
    )


def test_fixed_lots_accepts_without_changing_the_request() -> None:
    decision = check(fixed_profile())

    assert decision.action is RiskAction.ACCEPT
    assert decision.reason is RiskReason.OK
    assert decision.quantity == Decimal("0.10")
    assert decision.risk_pct == Decimal("0.1")


def test_risk_percent_sizing_sets_the_effective_quantity() -> None:
    profile = replace(
        STANDARD,
        sizing_mode=SizingMode.RISK_PERCENT,
        sizing_value=Decimal("1"),
    )
    decision = check(
        profile,
        open_intent("0.01", Decimal("1.0950")),
        price=Decimal("1.1000"),
    )

    assert decision.action is RiskAction.MODIFY
    assert decision.quantity == Decimal("0.20")
    assert decision.risk_pct == Decimal("1")
    assert decision.risk_amount == Decimal("100.00")


def test_per_trade_and_total_risk_caps_reduce_lots() -> None:
    profile = replace(
        STANDARD,
        sizing_mode=SizingMode.RISK_PERCENT,
        sizing_value=Decimal("1"),
        max_risk_per_trade_pct=Decimal("0.5"),
    )
    per_trade = check(profile, open_intent("0.01", Decimal("1.0950")))
    assert per_trade.action is RiskAction.MODIFY
    assert per_trade.reason is RiskReason.RISK_PER_TRADE
    assert per_trade.quantity == Decimal("0.10")
    assert per_trade.risk_pct == Decimal("0.5")

    remaining = check(
        profile,
        open_intent("0.01", Decimal("1.0950")),
        RiskState(open_risk_pct=Decimal("4.75")),
    )
    assert remaining.reason is RiskReason.TOTAL_RISK
    assert remaining.quantity == Decimal("0.05")
    assert remaining.risk_pct == Decimal("0.25")


@pytest.mark.parametrize(
    ("state", "reason"),
    [
        (RiskState(open_positions=3), RiskReason.POSITION_LIMIT),
        (RiskState(positions_by_symbol={"EURUSD": 1}), RiskReason.SYMBOL_POSITION_LIMIT),
        (RiskState(daily_pnl=Decimal("-600")), RiskReason.DAILY_LOSS),
        (RiskState(weekly_pnl=Decimal("-1100")), RiskReason.WEEKLY_LOSS),
        (RiskState(peak_equity=Decimal("12000"), equity=Decimal("9000")), RiskReason.DRAWDOWN),
        (RiskState(trades_today=20), RiskReason.TRADES_PER_DAY),
        (RiskState(consecutive_losses=3), RiskReason.CONSECUTIVE_LOSSES),
        (RiskState(margin_level_pct=Decimal("100")), RiskReason.MARGIN_LEVEL),
        (RiskState(spread_pips=Decimal("4")), RiskReason.SPREAD_TOO_HIGH),
        (RiskState(slippage_pips=Decimal("2")), RiskReason.SLIPPAGE_TOO_HIGH),
        (RiskState(friday_late=True), RiskReason.FRIDAY_FLAT),
        (RiskState(weekend=True), RiskReason.WEEKEND_FLAT),
    ],
)
def test_state_limits_reject_before_execution(state: RiskState, reason: RiskReason) -> None:
    decision = check(fixed_profile(friday_flat=True), state=state)

    assert decision.action is RiskAction.REJECT
    assert decision.reason is reason


def test_symbol_direction_and_stop_rules() -> None:
    blocked = check(fixed_profile(blocked_symbols=("EURUSD",)))
    assert blocked.reason is RiskReason.SYMBOL_BLOCKED

    not_allowed = check(fixed_profile(allowed_symbols=("GBPUSD",)))
    assert not_allowed.reason is RiskReason.SYMBOL_NOT_ALLOWED

    short_only = check(fixed_profile(allowed_direction="short"))
    assert short_only.reason is RiskReason.DIRECTION_NOT_ALLOWED

    missing = check(fixed_profile(), open_intent(stop_loss=None))
    assert missing.reason is RiskReason.STOP_REQUIRED

    tight = check(fixed_profile(), open_intent(stop_loss=Decimal("1.0998")))
    assert tight.reason is RiskReason.STOP_TOO_TIGHT

    wide = check(fixed_profile(), open_intent(stop_loss=Decimal("1.0790")))
    assert wide.reason is RiskReason.STOP_TOO_WIDE


def test_lot_cap_and_free_margin() -> None:
    capped = check(replace(STANDARD, sizing_value=Decimal("1"), max_lots=Decimal("0.05")))
    assert capped.action is RiskAction.MODIFY
    assert capped.reason is RiskReason.LOT_LIMIT
    assert capped.quantity == Decimal("0.05")

    no_margin = check(fixed_profile(), state=RiskState(free_margin=Decimal("10")))
    assert no_margin.action is RiskAction.REJECT
    assert no_margin.reason is RiskReason.FREE_MARGIN


def test_fixed_money_sizing_and_non_open_intents() -> None:
    profile = replace(
        STANDARD,
        sizing_mode=SizingMode.FIXED_MONEY,
        sizing_value=Decimal("50"),
    )
    decision = check(profile, open_intent("0.01", Decimal("1.0950")))

    assert decision.action is RiskAction.MODIFY
    assert decision.quantity == Decimal("0.10")
    assert decision.risk_pct == Decimal("0.5")

    accepted = RiskGuard(profile).check(
        Close(position_id="pos-1"),
        spec(),
        RiskState(),
        price=PRICE,
    )
    assert accepted.action is RiskAction.ACCEPT
    assert accepted.reason is RiskReason.OK


def test_hard_caps_are_applied_before_any_decision() -> None:
    guard = RiskGuard(
        replace(
            STANDARD,
            max_risk_per_trade_pct=Decimal("7"),
            max_total_open_risk_pct=Decimal("10"),
        )
    )

    assert guard.profile.max_risk_per_trade_pct == Decimal("2")
    assert {item.field for item in guard.clamped} == {"max_risk_per_trade_pct"}
