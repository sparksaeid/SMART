"""Portfolio mutation, equity identity and event ordering tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from smart_engine.events import EventType
from smart_engine.portfolio import Portfolio
from smart_engine.types import Fill, Side, SymbolSpec

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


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


def fill(
    *,
    side: Side = Side.BUY,
    quantity: str = "0.10",
    price: str = "1.1000",
    commission: str = "0.70",
    at: datetime = NOW,
    order_id: str = "order-1",
) -> Fill:
    return Fill(
        order_id=order_id,
        symbol="EURUSD",
        side=side,
        quantity=Decimal(quantity),
        price=Decimal(price),
        occurred_at=at,
        commission=Decimal(commission),
    )


def test_open_partial_close_and_full_close_keep_equity_identity() -> None:
    portfolio = Portfolio({"EURUSD": spec()}, balance="1000")

    opened = portfolio.apply(fill(), mark_prices={"EURUSD": Decimal("1.1050")})
    assert portfolio.balance == Decimal("999.30")
    assert opened.balance == Decimal("999.30")
    assert opened.floating_pnl == Decimal("50.0000")
    assert opened.equity == Decimal("1049.30")
    assert opened.margin_used == Decimal("110.500")
    assert opened.free_margin == Decimal("938.80")
    assert portfolio.position("EURUSD") is not None
    assert portfolio.position("EURUSD").quantity == Decimal("0.10")  # type: ignore[union-attr]

    partial = portfolio.apply(
        fill(
            side=Side.SELL,
            quantity="0.04",
            price="1.1050",
            commission="0.28",
            at=NOW + timedelta(hours=1),
        ),
        mark_prices={"EURUSD": Decimal("1.1050")},
    )
    assert portfolio.position("EURUSD") is not None
    assert portfolio.position("EURUSD").quantity == Decimal("0.06")  # type: ignore[union-attr]
    assert portfolio.balance == Decimal("1019.02")
    assert partial.floating_pnl == Decimal("30.0000")
    assert partial.equity == Decimal("1049.02")
    assert portfolio.realized_pnl == Decimal("20.0000")

    closed = portfolio.apply(
        fill(
            side=Side.SELL,
            quantity="0.06",
            price="1.1100",
            commission="0.42",
            at=NOW + timedelta(hours=2),
        ),
        mark_prices={"EURUSD": Decimal("1.1100")},
    )
    assert portfolio.position("EURUSD") is None
    assert portfolio.balance == Decimal("1078.60")
    assert closed.floating_pnl == Decimal("0")
    assert closed.equity == Decimal("1078.60")
    assert portfolio.realized_pnl == Decimal("80.0000")

    equity_events = [
        event for event in portfolio.events.events if event.event_type is EventType.EQUITY
    ]
    assert len(equity_events) == 3
    for event in equity_events:
        assert event.payload["equity"] == event.payload["balance"] + event.payload["floating_pnl"]
    assert [event.sequence for event in portfolio.events.events] == list(
        range(len(portfolio.events.events))
    )
    assert [event.event_type for event in portfolio.events.events[:2]] == [
        EventType.FILL,
        EventType.EQUITY,
    ]


def test_short_position_floating_pnl_and_missing_marks() -> None:
    portfolio = Portfolio({"EURUSD": spec()}, balance="1000")
    snapshot = portfolio.apply(
        fill(side=Side.SELL, commission="0"),
        mark_prices={"EURUSD": Decimal("1.0900")},
    )
    assert snapshot.floating_pnl == Decimal("100.0000")
    assert snapshot.equity == Decimal("1100.00")
    assert snapshot.free_margin == Decimal("991.00")

    with pytest.raises(ValueError):
        portfolio.snapshot({}, at=NOW)


def test_event_payloads_are_immutable() -> None:
    portfolio = Portfolio({"EURUSD": spec()}, balance="1000")
    portfolio.apply(fill(), mark_prices={"EURUSD": Decimal("1.1000")})
    event = portfolio.events.events[0]
    with pytest.raises(TypeError):
        event.payload["changed"] = True  # type: ignore[index]
