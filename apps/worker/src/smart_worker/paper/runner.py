"""Paper runner: live quotes into closed bars and the shared engine, never a broker."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from smart_engine.clock import LiveClock
from smart_engine.events import Event
from smart_engine.gates import EntryGate, GateDecision
from smart_engine.intents import Open
from smart_engine.orders import OrderLifecycle
from smart_engine.simulator import RiskApprover, Simulator, Strategy
from smart_engine.types import AccountSnapshot, Candle, SymbolSpec
from smart_engine.types import Timeframe as EngineTimeframe
from smart_marketdata.types import Quote
from smart_marketdata.types import Timeframe as MarketTimeframe

from smart_worker.paper.state import PaperCheckpoint

BarCallback = Callable[[Candle, AccountSnapshot], None]
CheckpointCallback = Callable[[dict[str, object]], None]


class PaperRunError(RuntimeError):
    """The quote stream cannot produce a paper result."""


@dataclass(frozen=True, slots=True)
class PaperRunResult:
    """Everything a paper stream produced; `source` is always paper."""

    bars: tuple[Candle, ...]
    snapshots: tuple[AccountSnapshot, ...]
    events: tuple[Event, ...]
    orders: tuple[OrderLifecycle, ...]
    final: AccountSnapshot
    source: str = "paper"


class _QuoteTime:
    def __init__(self) -> None:
        self.value: datetime | None = None

    def __call__(self) -> datetime:
        if self.value is None:
            raise RuntimeError("no quote has been received")
        return self.value


@dataclass(slots=True)
class _Bar:
    open_time: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    spread: Decimal
    ticks: int


class BarBuilder:
    """Aggregate quotes into closed engine bars; the partial bar is never emitted."""

    def __init__(self, symbol: str, timeframe: MarketTimeframe) -> None:
        self.symbol = symbol
        self.timeframe = timeframe
        self._current: _Bar | None = None

    def update(self, quote: Quote) -> Candle | None:
        if quote.symbol != self.symbol:
            raise ValueError(f"quote symbol {quote.symbol} does not match {self.symbol}")
        price = quote.mid
        open_time = self.floor(quote.time)
        if self._current is None or open_time == self._current.open_time:
            if self._current is None:
                self._current = _Bar(open_time, price, price, price, price, quote.spread, 1)
            else:
                bar = self._current
                bar.high = max(bar.high, price)
                bar.low = min(bar.low, price)
                bar.close = price
                bar.spread = quote.spread
                bar.ticks += 1
            return None
        if open_time < self._current.open_time:
            raise ValueError("quote time moved into a past bar")
        finished = self._finish()
        self._current = _Bar(open_time, price, price, price, price, quote.spread, 1)
        return finished

    def _finish(self) -> Candle:
        bar = self._current
        if bar is None:
            raise RuntimeError("no bar is open")
        return Candle(
            symbol=self.symbol,
            timeframe=EngineTimeframe(self.timeframe.value),
            open_time=bar.open_time,
            open=bar.open,
            high=bar.high,
            low=bar.low,
            close=bar.close,
            tick_volume=bar.ticks,
            spread=bar.spread,
        )

    def dump(self) -> dict[str, object] | None:
        bar = self._current
        if bar is None:
            return None
        return {
            "open_time": bar.open_time.isoformat(),
            "open": str(bar.open),
            "high": str(bar.high),
            "low": str(bar.low),
            "close": str(bar.close),
            "spread": str(bar.spread),
            "ticks": bar.ticks,
        }

    def load(self, payload: dict[str, object] | None) -> None:
        if self._current is not None:
            raise RuntimeError("bar builder already has an open bar")
        if payload is None:
            return
        moment = datetime.fromisoformat(str(payload["open_time"]))
        if moment.tzinfo is None or moment != self.floor(moment):
            raise ValueError("partial bar must start on a timeframe boundary")
        self._current = _Bar(
            open_time=moment.astimezone(UTC),
            open=Decimal(str(payload["open"])),
            high=Decimal(str(payload["high"])),
            low=Decimal(str(payload["low"])),
            close=Decimal(str(payload["close"])),
            spread=Decimal(str(payload["spread"])),
            ticks=int(str(payload["ticks"])),
        )

    def floor(self, moment: datetime) -> datetime:
        seconds = int(moment.timestamp())
        step = int(self.timeframe.duration.total_seconds())
        return datetime.fromtimestamp(seconds - seconds % step, tz=UTC)


class PaperRunner:
    def __init__(
        self,
        *,
        symbol: str,
        timeframe: MarketTimeframe,
        spec: SymbolSpec,
        strategy: Strategy,
        initial_balance: Decimal | int | str = Decimal("10000"),
        spread: Decimal | int | str = Decimal("0"),
        slippage: Decimal | int | str = Decimal("0"),
        risk: RiskApprover | None = None,
        entry_gate: EntryGate | None = None,
        on_gate: Callable[[Open, GateDecision], None] | None = None,
    ) -> None:
        if spec.symbol != symbol:
            raise ValueError("symbol spec does not match the runner symbol")
        self.symbol = symbol
        self.timeframe = timeframe
        self._source = _QuoteTime()
        self.clock = LiveClock(self._source)
        self._builder = BarBuilder(symbol, timeframe)
        self._engine = Simulator(
            spec=spec,
            strategy=strategy,
            spread=spread,
            slippage=slippage,
            risk=risk,
            initial_balance=initial_balance,
            entry_gate=entry_gate,
            on_gate=on_gate,
        )
        self._bars: list[Candle] = []
        self._last_bar_open: datetime | None = None
        self._order_cursor = 0
        self._event_cursor = 0

    def export_checkpoint(self) -> dict[str, object]:
        return PaperCheckpoint(
            symbol=self.symbol,
            timeframe=self.timeframe.value,
            bars=tuple(self._bars),
            partial=self._builder.dump(),
            last_bar_open=self._last_bar_open,
        ).to_payload()

    def restore(self, payload: dict[str, object]) -> None:
        checkpoint = PaperCheckpoint.from_payload(payload)
        if checkpoint.symbol != self.symbol or checkpoint.timeframe != self.timeframe.value:
            raise ValueError("checkpoint does not match this paper runner")
        if self._bars or self._builder.dump() is not None:
            raise RuntimeError("paper runner already has state")
        for bar in checkpoint.bars:
            self._engine.step(bar)
        self._bars = list(checkpoint.bars)
        self._last_bar_open = checkpoint.last_bar_open
        self._builder.load(checkpoint.partial)
        if checkpoint.bars:
            result = self._engine.result()
            self._order_cursor = len(result.orders)
            self._event_cursor = len(result.events)

    @property
    def last_bar_open(self) -> datetime | None:
        return self._last_bar_open

    def step(self, candle: Candle) -> PaperRunResult:
        if candle.symbol != self.symbol:
            raise ValueError("candle symbol does not match the runner")
        if candle.timeframe.value != self.timeframe.value:
            raise ValueError("candle timeframe does not match the runner")
        if self._last_bar_open is not None and candle.open_time <= self._last_bar_open:
            raise PaperRunError("bar was already processed")
        self._source.value = candle.close_time
        snapshot = self._engine.step(candle)
        self._bars.append(candle)
        self._last_bar_open = candle.open_time
        result = self._engine.result()
        orders = result.orders[self._order_cursor :]
        events = result.events[self._event_cursor :]
        self._order_cursor = len(result.orders)
        self._event_cursor = len(result.events)
        return PaperRunResult(
            bars=(candle,),
            snapshots=(snapshot,),
            events=tuple(events),
            orders=tuple(orders),
            final=snapshot,
        )

    async def run(
        self,
        quotes: AsyncIterator[Quote],
        *,
        on_bar: BarCallback | None = None,
        on_checkpoint: CheckpointCallback | None = None,
    ) -> PaperRunResult:
        session: list[Candle] = []
        snapshots: list[AccountSnapshot] = []
        async for quote in quotes:
            self._source.value = quote.time
            _ = self.clock.now
            if (
                self._last_bar_open is not None
                and self._builder.floor(quote.time) <= self._last_bar_open
            ):
                raise PaperRunError("quote is older than the checkpoint")
            candle = self._builder.update(quote)
            if candle is None:
                continue
            if self._last_bar_open is not None and candle.open_time <= self._last_bar_open:
                raise PaperRunError("bar was already processed")
            snapshot = self._engine.step(candle)
            session.append(candle)
            snapshots.append(snapshot)
            self._bars.append(candle)
            self._last_bar_open = candle.open_time
            if on_bar is not None:
                on_bar(candle, snapshot)
            if on_checkpoint is not None:
                on_checkpoint(self.export_checkpoint())
        if not session and not self._bars:
            raise PaperRunError("quote stream produced no closed bars")
        result = self._engine.result()
        orders = result.orders[self._order_cursor :]
        events = result.events[self._event_cursor :]
        self._order_cursor = len(result.orders)
        self._event_cursor = len(result.events)
        return PaperRunResult(
            bars=tuple(session),
            snapshots=tuple(snapshots),
            events=events,
            orders=orders,
            final=result.final,
        )
