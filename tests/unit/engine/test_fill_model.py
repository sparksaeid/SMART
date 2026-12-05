"""Fill model and simulated execution tests with hand-computed prices."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from smart_engine.execution import Rejected, SimulatedExecution
from smart_engine.fill import market_fill, resolve_position_exit, resting_fill
from smart_engine.types import (
    Candle,
    Fill,
    Order,
    OrderStatus,
    OrderType,
    Position,
    Side,
    SymbolSpec,
    Timeframe,
)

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
        commission_per_lot=Decimal("7"),
    )


def candle(
    *,
    open_value: str = "1.1000",
    high: str = "1.1010",
    low: str = "1.0990",
    close: str = "1.1000",
) -> Candle:
    return Candle(
        symbol="EURUSD",
        timeframe=Timeframe.M15,
        open_time=NOW,
        open=Decimal(open_value),
        high=Decimal(high),
        low=Decimal(low),
        close=Decimal(close),
    )


def order(
    *,
    order_type: OrderType = OrderType.MARKET,
    side: Side = Side.BUY,
    price: str | None = None,
    status: OrderStatus = OrderStatus.SUBMITTED,
    quantity: str = "0.10",
    filled: str = "0",
) -> Order:
    return Order(
        client_order_id="order-1",
        symbol="EURUSD",
        side=side,
        order_type=order_type,
        quantity=Decimal(quantity),
        created_at=NOW,
        price=Decimal(price) if price is not None else None,
        status=status,
        filled_quantity=Decimal(filled),
    )


def position(
    *, side: Side = Side.BUY, sl: str | None = "1.0950", tp: str | None = "1.1050"
) -> Position:
    return Position(
        position_id="pos-1",
        symbol="EURUSD",
        side=side,
        quantity=Decimal("0.10"),
        average_price=Decimal("1.1000"),
        opened_at=NOW,
        stop_loss=Decimal(sl) if sl is not None else None,
        take_profit=Decimal(tp) if tp is not None else None,
    )


def test_market_fill_applies_half_spread_slippage_and_commission() -> None:
    buy = market_fill(
        order(),
        candle(close="1.1000"),
        spec(),
        spread=Decimal("0.0002"),
        slippage=Decimal("0.0001"),
    )
    assert buy.price == Decimal("1.1002")
    assert buy.quantity == Decimal("0.10")
    assert buy.commission == Decimal("0.70")
    assert buy.slippage == Decimal("0.0001")

    sell = market_fill(
        order(side=Side.SELL),
        candle(close="1.1000"),
        spec(),
        spread=Decimal("0.0002"),
        slippage=Decimal("0.0001"),
    )
    assert sell.price == Decimal("1.0998")
    assert sell.slippage == Decimal("-0.0001")


def test_market_fill_uses_only_the_remaining_quantity() -> None:
    fill = market_fill(order(filled="0.04"), candle(), spec())
    assert fill.quantity == Decimal("0.06")
    assert fill.commission == Decimal("0.42")


def resting(order_value: Order, candle_value: Candle) -> Fill:
    result = resting_fill(order_value, candle_value, spec())
    assert result is not None
    return result


def test_resting_limit_and_stop_fills_use_gaps_correctly() -> None:
    limit = order(order_type=OrderType.LIMIT, price="1.0960")
    assert resting(limit, candle(open_value="1.0990", low="1.0950")).price == Decimal("1.0960")
    assert resting(limit, candle(open_value="1.0940", low="1.0930")).price == Decimal("1.0940")
    assert resting_fill(limit, candle(low="1.0970"), spec()) is None

    sell_limit = order(
        order_type=OrderType.LIMIT,
        side=Side.SELL,
        price="1.1040",
    )
    assert resting(sell_limit, candle(open_value="1.1010", high="1.1050")).price == Decimal(
        "1.1040"
    )

    buy_stop = order(order_type=OrderType.STOP, price="1.1040")
    assert resting(buy_stop, candle(open_value="1.1050", high="1.1060")).price == Decimal("1.1050")

    sell_stop = order(order_type=OrderType.STOP, side=Side.SELL, price="1.0960")
    assert resting(sell_stop, candle(open_value="1.0950", low="1.0940")).price == Decimal("1.0950")


def test_sl_wins_when_both_levels_touch_and_gaps_fill_at_open() -> None:
    exit_both = resolve_position_exit(
        position(),
        candle(high="1.1060", low="1.0940"),
    )
    assert exit_both is not None
    assert exit_both.reason == "stop_loss"
    assert exit_both.price == Decimal("1.0950")

    gap_down = resolve_position_exit(
        position(),
        candle(open_value="1.0900", high="1.0910", low="1.0890", close="1.0900"),
    )
    assert gap_down is not None
    assert gap_down.price == Decimal("1.0900")

    take_profit = resolve_position_exit(
        position(),
        candle(high="1.1060", low="1.0960"),
    )
    assert take_profit is not None
    assert take_profit.reason == "take_profit"
    assert take_profit.price == Decimal("1.1050")

    short_stop = resolve_position_exit(
        position(side=Side.SELL, sl="1.1050", tp="1.0950"),
        candle(high="1.1060", low="1.0940"),
    )
    assert short_stop is not None
    assert short_stop.reason == "stop_loss"
    assert short_stop.price == Decimal("1.1050")

    none = resolve_position_exit(
        position(),
        candle(high="1.1040", low="1.0960"),
    )
    assert none is None


def test_simulated_execution_returns_fill_rejected_and_status_errors() -> None:
    execution = SimulatedExecution(spec())
    fill = execution.execute(order(), candle())
    assert isinstance(fill, Fill)

    missed = execution.execute(
        order(order_type=OrderType.LIMIT, price="1.0900"),
        candle(low="1.0950"),
    )
    assert isinstance(missed, Rejected)
    assert "not touched" in missed.reason

    intent = execution.execute(order(status=OrderStatus.INTENT), candle())
    assert isinstance(intent, Rejected)
    assert "not executable" in intent.reason

    wrong_symbol = execution.execute(
        order(),
        Candle(
            symbol="GBPUSD",
            timeframe=Timeframe.M15,
            open_time=NOW,
            open=Decimal("1.1000"),
            high=Decimal("1.1010"),
            low=Decimal("1.0990"),
            close=Decimal("1.1000"),
        ),
    )
    assert isinstance(wrong_symbol, Rejected)
