"""Hand-calculated cost and net-P&L tests."""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from decimal import Decimal
from typing import Any, cast

import pytest
from smart_engine.costs import CostBreakdown, CostModel
from smart_engine.types import Side, SymbolSpec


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
        commission_per_lot=Decimal("7"),
        swap_long=Decimal("-1.5"),
        swap_short=Decimal("0.5"),
    )


def test_buy_trade_reproduces_hand_calculated_net_pnl() -> None:
    model = CostModel()
    costs = model.costs(
        spec(),
        Side.BUY,
        "0.10",
        spread="0.0002",
        slippage="0.0001",
        nights=2,
    )
    assert costs.spread == Decimal("2.0000")
    assert costs.commission == Decimal("0.70")
    assert costs.swap == Decimal("-0.30")
    assert costs.slippage == Decimal("1.0000")
    assert costs.total == Decimal("3.4000")
    assert costs.net_pnl("50") == Decimal("46.6000")

    assert model.net_pnl(
        spec(),
        Side.BUY,
        "1.1000",
        "1.1050",
        "0.10",
        spread="0.0002",
        slippage="0.0001",
        nights=2,
    ) == Decimal("46.6000")


def test_sell_trade_uses_short_swap_and_direction() -> None:
    model = CostModel()
    gross = model.gross_pnl(spec(), Side.SELL, "1.1050", "1.1000", "0.10")
    assert gross == Decimal("50.0000")

    costs = model.costs(spec(), Side.SELL, "0.10", spread="0.0002", nights=3)
    assert costs.swap == Decimal("0.150")
    assert costs.total == Decimal("2.850")
    assert costs.net_pnl(gross) == Decimal("47.150")


def test_zero_nights_has_no_swap_and_costs_are_frozen() -> None:
    model = CostModel()
    costs = model.costs(spec(), Side.BUY, "0.10")
    assert costs.swap == Decimal("0")
    assert isinstance(costs, CostBreakdown)
    with pytest.raises(FrozenInstanceError):
        costs.spread = Decimal("1")  # type: ignore[misc]


def test_cost_and_pnl_validation_rejects_float_and_invalid_values() -> None:
    model = CostModel()
    with pytest.raises(TypeError):
        model.costs(spec(), Side.BUY, cast(Any, 0.1))
    with pytest.raises(ValueError):
        model.costs(spec(), Side.BUY, "0.10", spread="-0.1")
    with pytest.raises(ValueError):
        model.costs(spec(), Side.BUY, "0.10", nights=-1)
    with pytest.raises(TypeError):
        model.costs(spec(), Side.BUY, "0.10", nights=cast(Any, 1.5))
    with pytest.raises(TypeError):
        model.gross_pnl(spec(), Side.BUY, cast(Any, 1.1), "1.2", "0.1")
    with pytest.raises(ValueError):
        model.gross_pnl(spec(), Side.BUY, "0", "1.2", "0.1")
