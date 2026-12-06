"""Deterministic event loop shared by backtest, paper and live runners."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol

from smart_core.money import ZERO, decimal_value

from smart_engine.clock import SimClock
from smart_engine.context import Context, MarketDataView
from smart_engine.events import Event, EventStream, EventType
from smart_engine.execution import ExecutionModel, Rejected, SimulatedExecution, Unknown
from smart_engine.intents import Close, Intent, Modify, Nothing, Open
from smart_engine.orders import OrderLifecycle
from smart_engine.portfolio import Portfolio
from smart_engine.types import (
    AccountSnapshot,
    Candle,
    Fill,
    OrderStatus,
    Side,
    SymbolSpec,
)


class Strategy(Protocol):
    def on_bar(self, context: Context) -> Intent: ...


class RiskApprover(Protocol):
    def approve(self, intent: Open, context: Context) -> bool: ...


class AllowAllRisk:
    def approve(self, intent: Open, context: Context) -> bool:
        return True


@dataclass(frozen=True, slots=True)
class SimulationResult:
    events: tuple[Event, ...]
    final: AccountSnapshot
    orders: tuple[OrderLifecycle, ...]


class Simulator:
    """Single-symbol deterministic event loop for P2."""

    def __init__(
        self,
        *,
        spec: SymbolSpec,
        strategy: Strategy,
        candles: Sequence[Candle],
        initial_balance: Decimal | int | str = Decimal("1000"),
        spread: Decimal | int | str = ZERO,
        slippage: Decimal | int | str = ZERO,
        risk: RiskApprover | None = None,
        execution: ExecutionModel | None = None,
    ) -> None:
        self.spec = spec
        self.strategy = strategy
        self.candles = tuple(candles)
        if not self.candles:
            raise ValueError("simulator requires at least one candle")
        self.spread = decimal_value(spread, field="spread")
        self.slippage = decimal_value(slippage, field="slippage")
        self.clock = SimClock(self.candles[0].open_time)
        self.events = EventStream()
        self.portfolio = Portfolio(
            {spec.symbol: spec},
            balance=initial_balance,
            events=self.events,
        )
        self.execution: ExecutionModel = execution or SimulatedExecution(spec)
        self.risk: RiskApprover = risk or AllowAllRisk()
        self.view = MarketDataView.from_candles(self.candles)
        self._orders: list[OrderLifecycle] = []
        self._order_counter = 0

    def _new_order(self, intent: Open, at: datetime) -> OrderLifecycle:
        self._order_counter += 1
        return OrderLifecycle.from_intent(
            intent,
            client_order_id=f"ord-{self._order_counter:06d}",
            created_at=at,
        )

    def _order_event(self, lifecycle: OrderLifecycle, at: datetime, status: str) -> None:
        self.events.emit(
            EventType.ORDER,
            at=at,
            payload={
                "client_order_id": lifecycle.client_order_id,
                "symbol": lifecycle.order.symbol,
                "side": lifecycle.order.side.value,
                "quantity": lifecycle.order.quantity,
                "status": status,
            },
        )

    def _execute(self, intent: Open, candle: Candle) -> None:
        lifecycle = self._new_order(intent, self.clock.now)
        lifecycle = lifecycle.transition(OrderStatus.RISK_CHECKED, at=self.clock.now)
        lifecycle = lifecycle.transition(OrderStatus.SUBMITTED, at=self.clock.now)

        if not self.risk.approve(intent, self._context(candle)):
            lifecycle = lifecycle.transition(
                OrderStatus.REJECTED,
                at=self.clock.now,
                reason="risk_rejected",
            )
            self._order_event(lifecycle, self.clock.now, "rejected")
            self._orders.append(lifecycle)
            return

        result = self.execution.execute(
            lifecycle.order,
            candle,
            spread=candle.spread if candle.spread is not None else self.spread,
            slippage=self.slippage,
        )
        if isinstance(result, Fill):
            lifecycle = lifecycle.transition(
                OrderStatus.FILLED,
                at=result.occurred_at,
                average_fill_price=result.price,
            )
            self._order_event(lifecycle, result.occurred_at, "filled")
            self._orders.append(lifecycle)
            self.portfolio.apply(result, mark_prices={self.spec.symbol: candle.close})
            return

        reason = result.reason if isinstance(result, (Rejected, Unknown)) else "rejected"
        lifecycle = lifecycle.transition(
            OrderStatus.REJECTED,
            at=self.clock.now,
            reason=reason,
        )
        self._order_event(lifecycle, self.clock.now, "rejected")
        self._orders.append(lifecycle)

    def _context(self, candle: Candle) -> Context:
        return Context(
            view=self.view,
            symbol=self.spec.symbol,
            timeframe=candle.timeframe,
            now=self.clock.now,
            account=self.portfolio.snapshot(
                {self.spec.symbol: candle.close},
                at=self.clock.now,
            ),
            position=self.portfolio.position(self.spec.symbol),
            symbol_spec=self.spec,
        )

    def run(self) -> SimulationResult:
        for candle in self.candles:
            self.clock.advance_to(candle.close_time)
            context = self._context(candle)
            intent = self.strategy.on_bar(context)
            self.events.emit(
                EventType.SIGNAL,
                at=self.clock.now,
                payload={"intent": type(intent).__name__},
            )

            if isinstance(intent, Open):
                self._execute(intent, candle)
            elif isinstance(intent, Close):
                position = self.portfolio.position(self.spec.symbol)
                if position is not None and position.position_id == intent.position_id:
                    quantity = intent.quantity or position.quantity
                    quantity = min(quantity, position.quantity)
                    self._execute(
                        Open(
                            symbol=self.spec.symbol,
                            side=Side.SELL if position.side is Side.BUY else Side.BUY,
                            quantity=quantity,
                        ),
                        candle,
                    )
            elif isinstance(intent, (Modify, Nothing)):
                continue

        final = self.portfolio.snapshot(
            {self.spec.symbol: self.candles[-1].close},
            at=self.clock.now,
        )
        return SimulationResult(
            events=self.events.events,
            final=final,
            orders=tuple(self._orders),
        )
