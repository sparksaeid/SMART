"""Lot rounding, risk sizing and margin tests."""

from __future__ import annotations

from decimal import Decimal
from typing import Any, cast

import pytest
from smart_engine.sizing import margin_required, round_lot_down, size_position
from smart_engine.types import SymbolSpec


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
    )


def test_lot_rounding_always_rounds_down() -> None:
    assert round_lot_down("0.013", spec()) == Decimal("0.01")
    assert round_lot_down("0.019", spec()) == Decimal("0.01")
    assert round_lot_down("0.009", spec()) is None
    assert round_lot_down("150", spec()) == Decimal("100")
    assert round_lot_down("0.01", spec()) == Decimal("0.01")


def test_risk_sizing_produces_a_valid_lot_and_margin() -> None:
    result = size_position(
        spec(),
        equity="1000",
        free_margin="100",
        risk_percent="1",
        stop_distance="0.0050",
        price="1.1000",
    )
    assert result.reason == "ok"
    assert result.lots == Decimal("0.02")
    assert result.margin == Decimal("22.0000")


def test_unfunded_minimum_is_rejected_not_raised() -> None:
    below_min = size_position(
        spec(),
        equity="10",
        free_margin="10",
        risk_percent="1",
        stop_distance="0.0100",
        price="1.1000",
    )
    assert below_min.lots is None
    assert below_min.reason == "below_min_lot"

    insufficient = size_position(
        spec(),
        equity="1000",
        free_margin="100",
        risk_percent="10",
        stop_distance="0.0010",
        price="1.1000",
    )
    assert insufficient.lots is None
    assert insufficient.reason == "insufficient_margin"
    assert insufficient.margin is not None
    assert insufficient.margin > Decimal("100")


def test_margin_and_sizing_validation() -> None:
    assert margin_required(spec(), "0.10", "1.1000") == Decimal("110.0000")
    with pytest.raises(TypeError):
        round_lot_down(cast(Any, 0.013), spec())
    with pytest.raises(ValueError):
        size_position(
            spec(),
            equity="1000",
            free_margin="100",
            risk_percent="0",
            stop_distance="0.005",
            price="1.1",
        )
    with pytest.raises(ValueError):
        size_position(
            spec(),
            equity="1000",
            free_margin="100",
            risk_percent="101",
            stop_distance="0.005",
            price="1.1",
        )
    with pytest.raises(ValueError):
        size_position(
            spec(),
            equity="1000",
            free_margin="100",
            risk_percent="1",
            stop_distance="0",
            price="1.1",
        )
    with pytest.raises(TypeError):
        margin_required(spec(), cast(Any, 0.1), "1.1")
