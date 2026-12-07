"""Paper runner: live quotes into closed bars and the shared engine, never a broker."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from smart_engine.clock import LiveClock
from smart_engine.events import Event
from smart_engine.orders import OrderLifecycle
from smart_engine.simulator import RiskApprover, Simulator, Strategy
from smart_engine.types import AccountSnapshot, Candle, SymbolSpec
from smart_engine.types import Timeframe as EngineTimeframe
from smart_marketdata.types import Quote
from smart_marketdata.types import Timeframe as MarketTimeframe

BarCallback = Callable[[Candle, AccountSnapshot], None]


class PaperRunError(RuntimeError):
    """The quote stream cannot produce a paper result."""


@dataclass(frozen=True, slots=True)
class PaperRunResult:
    """Everything a paper stream produced; `source` is always paper."""

    bars: tuple[Candle, ...]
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
        open_time = self._floor(quote.time)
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

    def _floor(self, moment: datetime) -> datetime:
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
        )

    async def run(
        self,
        quotes: AsyncIterator[Quote],
        *,
        on_bar: BarCallback | None = None,
    ) -> PaperRunResult:
        bars: list[Candle] = []
        async for quote in quotes:
            self._source.value = quote.time
            _ = self.clock.now
            candle = self._builder.update(quote)
            if candle is None:
                continue
            snapshot = self._engine.step(candle)
            bars.append(candle)
            if on_bar is not None:
                on_bar(candle, snapshot)
        if not bars:
            raise PaperRunError("quote stream produced no closed bars")
        result = self._engine.result()
        return PaperRunResult(
            bars=tuple(bars),
            events=result.events,
            orders=result.orders,
            final=result.final,
        )
