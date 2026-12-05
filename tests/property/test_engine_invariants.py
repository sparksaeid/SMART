"""Hypothesis invariants for the engine money and position paths."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import hypothesis.strategies as st
from hypothesis import given, settings
from smart_engine.portfolio import Portfolio
from smart_engine.types import Fill, Side, SymbolSpec

BASE = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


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


@st.composite
def scenarios(draw: st.DrawFn) -> tuple[list[Fill], list[Decimal]]:
    count = draw(st.integers(min_value=1, max_value=12))
    fills: list[Fill] = []
    marks: list[Decimal] = []
    for index in range(count):
        fills.append(
            Fill(
                order_id=f"order-{index}",
                symbol="EURUSD",
                side=draw(st.sampled_from([Side.BUY, Side.SELL])),
                quantity=draw(
                    st.decimals(
                        min_value=Decimal("0.01"),
                        max_value=Decimal("1"),
                        places=2,
                    )
                ),
                price=draw(
                    st.decimals(
                        min_value=Decimal("1.0000"),
                        max_value=Decimal("1.5000"),
                        places=4,
                    )
                ),
                occurred_at=BASE + timedelta(minutes=index),
                commission=draw(
                    st.decimals(
                        min_value=Decimal("0"),
                        max_value=Decimal("1"),
                        places=2,
                    )
                ),
            )
        )
        marks.append(
            draw(
                st.decimals(
                    min_value=Decimal("1.0000"),
                    max_value=Decimal("1.5000"),
                    places=4,
                )
            )
        )
    return fills, marks


@settings(max_examples=10_000, deadline=None)
@given(scenarios())
def test_portfolio_invariants_hold_for_generated_fills(
    scenario: tuple[list[Fill], list[Decimal]],
) -> None:
    fills, marks = scenario
    portfolio = Portfolio({"EURUSD": spec()}, balance="1000")

    for fill, mark in zip(fills, marks, strict=True):
        snapshot = portfolio.apply(fill, mark_prices={"EURUSD": mark})
        assert snapshot.equity == snapshot.balance + snapshot.floating_pnl
        assert snapshot.margin_used >= 0
        assert snapshot.free_margin >= 0
        for position in portfolio.positions:
            assert position.quantity > 0
