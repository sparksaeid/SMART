"""Deterministic event loop shared by backtest, paper and live runners."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal
from typing import Protocol

from smart_core.money import ZERO, decimal_value

from smart_engine.clock import SimClock
from smart_engine.context import Context, MarketDataView
from smart_engine.events import Event, EventStream, EventType
from smart_engine.execution import ExecutionModel, Rejected, SimulatedExecution, Unknown
from smart_engine.fill import resolve_position_exit
from smart_engine.gates import EntryGate, GateDecision
from smart_engine.intents import Close, Intent, Modify, ModifyPosition, Nothing, Open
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
    def on_bar(self, context: Context) -> list[Intent]: ...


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
    """Single-symbol deterministic event loop for P2 and incremental paper/live use."""

    def __init__(
        self,
        *,
        spec: SymbolSpec,
        strategy: Strategy,
        candles: Sequence[Candle] | None = None,
        initial_balance: Decimal | int | str = Decimal("1000"),
        spread: Decimal | int | str = ZERO,
        slippage: Decimal | int | str = ZERO,
        risk: RiskApprover | None = None,
        execution: ExecutionModel | None = None,
        on_bar: Callable[[AccountSnapshot, datetime], None] | None = None,
        entry_gate: EntryGate | None = None,
        on_gate: Callable[[Open, GateDecision], None] | None = None,
    ) -> None:
        self.spec = spec
        self.strategy = strategy
        self.candles = tuple(candles or ())
        if candles is not None and not self.candles:
            raise ValueError("simulator requires at least one candle")
        self.spread = decimal_value(spread, field="spread")
        self.slippage = decimal_value(slippage, field="slippage")
        self.clock: SimClock | None = SimClock(self.candles[0].open_time) if self.candles else None
        self.events = EventStream()
        self.portfolio = Portfolio(
            {spec.symbol: spec},
            balance=initial_balance,
            events=self.events,
        )
        self.execution: ExecutionModel = execution or SimulatedExecution(spec)
        self.risk: RiskApprover = risk or AllowAllRisk()
        self.view = MarketDataView.from_candles(self.candles)
        self._history = list(self.candles)
        self._orders: list[OrderLifecycle] = []
        self._order_counter = 0
        self._on_bar = on_bar
        self._entry_gate = entry_gate
        self._on_gate = on_gate

    @property
    def now(self) -> datetime:
        if self.clock is None:
            raise RuntimeError("simulator has no active clock")
        return self.clock.now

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

    def _execute(self, intent: Open, candle: Candle, *, entry: bool = True) -> None:
        context = self._context(candle)
        blocked: GateDecision | None = None
        if entry and self._entry_gate is not None:
            decision = self._entry_gate.evaluate(intent, context)
            if self._on_gate is not None:
                self._on_gate(intent, decision)
            if not decision.allowed:
                blocked = decision
            elif decision.quantity is not None and decision.quantity != intent.quantity:
                intent = replace(intent, quantity=decision.quantity)

        lifecycle = self._new_order(intent, self.now)
        lifecycle = lifecycle.transition(OrderStatus.RISK_CHECKED, at=self.now)
        lifecycle = lifecycle.transition(OrderStatus.SUBMITTED, at=self.now)
        if blocked is not None:
            lifecycle = lifecycle.transition(
                OrderStatus.REJECTED,
                at=self.now,
                reason=f"gate:{blocked.reason}",
            )
            self._order_event(lifecycle, self.now, "rejected")
            self._orders.append(lifecycle)
            return
        if not self.risk.approve(intent, context):
            lifecycle = lifecycle.transition(
                OrderStatus.REJECTED,
                at=self.now,
                reason="risk_rejected",
            )
            self._order_event(lifecycle, self.now, "rejected")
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
            if intent.stop_loss is not None or intent.take_profit is not None:
                position = self.portfolio.position(intent.symbol)
                if position is not None:
                    self.portfolio.protect(
                        position.position_id,
                        stop_loss=intent.stop_loss,
                        take_profit=intent.take_profit,
                    )
            return

        reason = result.reason if isinstance(result, (Rejected, Unknown)) else "rejected"
        lifecycle = lifecycle.transition(
            OrderStatus.REJECTED,
            at=self.now,
            reason=reason,
        )
        self._order_event(lifecycle, self.now, "rejected")
        self._orders.append(lifecycle)

    def _close(self, intent: Close, candle: Candle) -> None:
        position = self.portfolio.position(self.spec.symbol)
        if position is None or position.position_id != intent.position_id:
            return
        quantity = intent.quantity or position.quantity
        quantity = min(quantity, position.quantity)
        self._execute(
            Open(
                symbol=self.spec.symbol,
                side=Side.SELL if position.side is Side.BUY else Side.BUY,
                quantity=quantity,
            ),
            candle,
            entry=False,
        )

    def _resolve_exit(self, candle: Candle) -> None:
        position = self.portfolio.position(self.spec.symbol)
        if position is None:
            return
        exit = resolve_position_exit(position, candle)
        if exit is None:
            return
        side = Side.SELL if position.side is Side.BUY else Side.BUY
        fill = Fill(
            order_id=f"exit-{position.position_id}",
            symbol=self.spec.symbol,
            side=side,
            quantity=position.quantity,
            price=exit.price,
            occurred_at=exit.at,
            commission=self.spec.commission_per_lot * position.quantity,
        )
        self.events.emit(
            EventType.ORDER,
            at=exit.at,
            payload={
                "client_order_id": fill.order_id,
                "symbol": fill.symbol,
                "side": side.value,
                "quantity": fill.quantity,
                "status": f"exit_{exit.reason}",
            },
        )
        self.portfolio.apply(fill, mark_prices={self.spec.symbol: candle.close})

    def _modify_position(self, intent: ModifyPosition, candle: Candle) -> None:
        position = next(
            (item for item in self.portfolio.positions if item.position_id == intent.position_id),
            None,
        )
        if position is None:
            return
        long = position.side is Side.BUY
        stop_ok = intent.stop_loss is None or (
            intent.stop_loss < candle.close if long else intent.stop_loss > candle.close
        )
        target_ok = intent.take_profit is None or (
            intent.take_profit > candle.close if long else intent.take_profit < candle.close
        )
        if not stop_ok or not target_ok:
            return
        updated = self.portfolio.protect(
            intent.position_id,
            stop_loss=intent.stop_loss,
            take_profit=intent.take_profit,
        )
        if updated is None:
            return
        self.events.emit(
            EventType.ORDER,
            at=self.now,
            payload={
                "client_order_id": f"modify-{updated.position_id}",
                "symbol": updated.symbol,
                "side": updated.side.value,
                "quantity": updated.quantity,
                "status": "modified",
            },
        )

    def _context(self, candle: Candle) -> Context:
        return Context(
            view=self.view,
            symbol=self.spec.symbol,
            timeframe=candle.timeframe,
            now=self.now,
            account=self.portfolio.snapshot(
                {self.spec.symbol: candle.close},
                at=self.now,
            ),
            position=self.portfolio.position(self.spec.symbol),
            symbol_spec=self.spec,
        )

    def step(self, candle: Candle) -> AccountSnapshot:
        """Process one closed candle and return the account snapshot after it."""
        if candle.symbol != self.spec.symbol:
            raise ValueError(f"candle symbol {candle.symbol} does not match {self.spec.symbol}")
        self._history.append(candle)
        self.view = MarketDataView.from_candles(self._history)
        return self._process(candle)

    def result(self) -> SimulationResult:
        if not self._history:
            raise ValueError("simulator has not processed any candle")
        final = self.portfolio.snapshot(
            {self.spec.symbol: self._history[-1].close},
            at=self.now,
        )
        return SimulationResult(
            events=self.events.events,
            final=final,
            orders=tuple(self._orders),
        )

    def run(self) -> SimulationResult:
        if not self.candles:
            raise ValueError("simulator requires at least one candle")
        for candle in self.candles:
            self._process(candle)
        return self.result()

    def _process(self, candle: Candle) -> AccountSnapshot:
        if self.clock is None:
            self.clock = SimClock(candle.open_time)
        self.clock.advance_to(candle.close_time)
        self._resolve_exit(candle)
        context = self._context(candle)
        intents = self.strategy.on_bar(context)
        if not intents:
            self.events.emit(
                EventType.SIGNAL,
                at=self.now,
                payload={"intent": "Nothing"},
            )
        for intent in intents:
            self.events.emit(
                EventType.SIGNAL,
                at=self.now,
                payload={"intent": type(intent).__name__},
            )
            if isinstance(intent, Open):
                self._execute(intent, candle)
            elif isinstance(intent, Close):
                self._close(intent, candle)
            elif isinstance(intent, ModifyPosition):
                self._modify_position(intent, candle)
            elif isinstance(intent, (Modify, Nothing)):
                continue

        snapshot = self.portfolio.snapshot(
            {self.spec.symbol: candle.close},
            at=self.now,
        )
        if self._on_bar is not None:
            self._on_bar(snapshot, self.now)
        return snapshot
