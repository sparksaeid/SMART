# Implementation Plan: Engine Core

**Feature**: `002-engine-core`
**Status**: Planned
**Constitution**: principles II, III, V, VII

## Technical context

Pure Python 3.12 library in `packages/engine`, with shared types from `packages/core`. NumPy is
used only for indicator arrays; all financial values cross the boundary as `Decimal`. No network,
database, filesystem, environment, logging or wall clock inside the engine.

## Module layout

```
packages/engine/src/smart_engine/
  types.py          Candle, SymbolSpec, Side, OrderType, Position, AccountSnapshot
  clock.py          Clock protocol, SimClock, LiveClock
  indicators.py     SMA, EMA, ATR, RSI (vectorized, causal)
  context.py        read-only Context for strategies (bars, position, account, now)
  intents.py        Open, Modify, Close, Nothing
  execution.py      ExecutionModel protocol, SimulatedExecution
  fill.py           bar-close and intrabar fill rules
  costs.py          spread, commission, swap, slippage, contract specs
  portfolio.py      positions, balance, equity, P&L, exposure
  events.py         typed event stream
  simulator.py      deterministic event loop and recorder
```

`strategy_sdk` defines the strategy interface; `engine` depends on it, never the reverse. `risk`
is called between intent and execution through a protocol, so P2 can test with a permissive fake
and P8 plugs the real Risk Guard.

## Core contracts

- `Clock.now` and `Clock.advance_to` are explicit; `LiveClock` reads a monotonic source injected by
  the runner.
- `MarketDataView.bars(symbol, timeframe, count)` returns only closed bars up to `now`.
- `ExecutionModel` receives a risk-approved order and returns `Fill`, `Rejected` or `Unknown`.
  `Unknown` retains risk until reconciliation.
- `CostModel` returns a `Decimal` breakdown for a hypothetical fill; it never mutates portfolio.
- `Portfolio.apply(fill)` is the only place that changes cash/positions; it enforces invariants.
- Events are immutable dataclasses with `event_id`, `occurred_at`, `sequence` and a redacted
  payload. The recorder writes them to an artifact; the live runner publishes them.

## Fill model

`docs/engine/fill-model.md` records:

- Decisions on bar close use the closed bar's OHLC and configured spread.
- SL/TP inside a bar use M1 (or the lowest available) bars; if both are touched in the same
  lower bar, SL wins (conservative).
- Gaps fill at the first available price, not the requested price.
- Slippage is a configured fixed/relative model; commission and swap are per symbol.
- Weekend/market-closed behavior and session boundaries are explicit.

## Determinism

- No wall clock, randomness, hash-order iteration or floating accumulation in financial paths.
- All collections are ordered; UUIDs are seeded/injected in tests; timestamps come from the clock.
- `cache_key` inputs (strategy version, params hash, symbols, timeframe, period, costs,
  `data_version`) are canonical JSON with sorted keys.

## Testing

- Unit: indicators against hand-computed values; costs; lot rounding; margin.
- Property (hypothesis): equity identity, no negative volume, no oversell, determinism.
- Look-ahead canary: a strategy that reads `bars(n+1)` must fail.
- Golden: fixed candles + Smart fixture after P3.
- Parity: replay the same event stream through `Simulated` and a fake broker-backed adapter.
- Performance: `pytest -m slow` benchmark with a 10 s gate on the CI fixture.

## Risks

- Float leakage: add a boundary test that inspects order/position/account types.
- Intrabar ambiguity: document and test the conservative rule; never silently pick TP.
- Performance vs. correctness: profile before vectorizing; keep the event loop simple.
- Timezone/DST: engine works in UTC; session gates handle local time (P8).

## ADRs

- 0001 modular monolith; 0005 MT5 connectivity (adapter boundary only).
