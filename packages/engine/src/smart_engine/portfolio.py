"""Single mutation path for fills, positions, balance, equity and events."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from datetime import datetime
from decimal import Decimal

from smart_core.money import ZERO, decimal_value

from smart_engine.events import EventStream, EventType
from smart_engine.sizing import margin_required
from smart_engine.types import AccountSnapshot, Fill, Position, Side, SymbolSpec


class Portfolio:
    def __init__(
        self,
        specs: Mapping[str, SymbolSpec],
        *,
        balance: Decimal | int | str = ZERO,
        events: EventStream | None = None,
    ) -> None:
        self._specs = dict(specs)
        self._balance = decimal_value(balance, field="balance")
        self._realized_pnl = ZERO
        self._positions: dict[str, Position] = {}
        self._position_counter = 0
        self._events = events or EventStream()

    @property
    def balance(self) -> Decimal:
        return self._balance

    @property
    def realized_pnl(self) -> Decimal:
        return self._realized_pnl

    @property
    def events(self) -> EventStream:
        return self._events

    @property
    def positions(self) -> tuple[Position, ...]:
        return tuple(self._positions.values())

    def position(self, symbol: str) -> Position | None:
        return self._positions.get(symbol)

    def _new_position(self, fill: Fill, quantity: Decimal) -> Position:
        self._position_counter += 1
        return Position(
            position_id=f"pos-{self._position_counter:06d}",
            symbol=fill.symbol,
            side=fill.side,
            quantity=quantity,
            average_price=fill.price,
            opened_at=fill.occurred_at,
        )

    def protect(
        self,
        position_id: str,
        *,
        stop_loss: Decimal | None = None,
        take_profit: Decimal | None = None,
    ) -> Position | None:
        """Update the protective levels of one open position; None means unchanged."""
        for symbol, position in self._positions.items():
            if position.position_id != position_id:
                continue
            updated = replace(
                position,
                stop_loss=position.stop_loss if stop_loss is None else stop_loss,
                take_profit=position.take_profit if take_profit is None else take_profit,
            )
            self._positions[symbol] = updated
            return updated
        return None

    def apply(self, fill: Fill, *, mark_prices: Mapping[str, Decimal]) -> AccountSnapshot:
        spec = self._specs.get(fill.symbol)
        if spec is None:
            raise ValueError(f"missing symbol spec for {fill.symbol}")

        self._balance -= fill.commission + fill.swap
        current = self._positions.get(fill.symbol)
        if current is None:
            self._positions[fill.symbol] = self._new_position(fill, fill.quantity)
        elif current.side is fill.side:
            total = current.quantity + fill.quantity
            average = (
                current.average_price * current.quantity + fill.price * fill.quantity
            ) / total
            self._positions[fill.symbol] = replace(
                current,
                quantity=total,
                average_price=average,
            )
        else:
            closed = min(current.quantity, fill.quantity)
            direction = Decimal(1) if current.side is Side.BUY else Decimal(-1)
            gross = (fill.price - current.average_price) * closed * spec.contract_size * direction
            self._balance += gross
            self._realized_pnl += gross
            remaining = current.quantity - closed
            if remaining == 0:
                del self._positions[fill.symbol]
            else:
                self._positions[fill.symbol] = replace(
                    current,
                    quantity=remaining,
                    realized_pnl=current.realized_pnl + gross,
                )
            if fill.quantity > closed:
                self._positions[fill.symbol] = self._new_position(
                    fill,
                    fill.quantity - closed,
                )

        self._events.emit(
            EventType.FILL,
            at=fill.occurred_at,
            payload={
                "order_id": fill.order_id,
                "symbol": fill.symbol,
                "side": fill.side.value,
                "quantity": fill.quantity,
                "price": fill.price,
                "commission": fill.commission,
                "swap": fill.swap,
                "balance": self._balance,
                "realized_pnl": self._realized_pnl,
            },
        )
        snapshot = self.snapshot(mark_prices, at=fill.occurred_at)
        self._events.emit(
            EventType.EQUITY,
            at=fill.occurred_at,
            payload={
                "balance": snapshot.balance,
                "floating_pnl": snapshot.floating_pnl,
                "equity": snapshot.equity,
                "margin_used": snapshot.margin_used,
                "free_margin": snapshot.free_margin,
            },
        )
        return snapshot

    def snapshot(self, mark_prices: Mapping[str, Decimal], *, at: datetime) -> AccountSnapshot:
        floating = ZERO
        margin = ZERO
        for symbol, position in self._positions.items():
            if symbol not in mark_prices:
                raise ValueError(f"missing mark price for {symbol}")
            spec = self._specs[symbol]
            mark = decimal_value(mark_prices[symbol], field=f"mark[{symbol}]")
            direction = Decimal(1) if position.side is Side.BUY else Decimal(-1)
            floating += (
                (mark - position.average_price) * position.quantity * spec.contract_size * direction
            )
            margin += margin_required(spec, position.quantity, mark)

        equity = self._balance + floating
        free_margin = max(ZERO, equity - margin)
        return AccountSnapshot(
            balance=self._balance,
            equity=equity,
            margin_used=margin,
            free_margin=free_margin,
            floating_pnl=floating,
            as_of=at,
        )
