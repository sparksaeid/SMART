# Tasks: Engine Core

**Feature**: `002-engine-core`
**Status**: Planned
**Rule**: tests-first for engine/money paths. One task at a time, <= ~5 files.

### T-002-01 - Define engine types and Decimal policy
- **Status**: done 2026-12-05
- **Goal**: Immutable Candle/SymbolSpec/Order/Position/Fill/Account types and Decimal context.
- **Files**: `packages/engine/src/smart_engine/types.py`, `packages/core/src/smart_core/money.py`.
- **Acceptance**: types are frozen; money rejects float at construction; precision is centralized.
- **Test**: `tests/unit/engine/test_types.py`
- **Requirements**: EN-4, EN-5, FR-055
- **Depends**: none

### T-002-02 - Implement the explicit clocks
- **Status**: done 2026-12-05
- **Goal**: `SimClock` and `LiveClock` protocols with deterministic advancement.
- **Files**: `packages/engine/src/smart_engine/clock.py`.
- **Acceptance**: no engine code reads wall time; a test clock can jump gaps and weekends.
- **Test**: `tests/unit/engine/test_clock.py`
- **Requirements**: EN-1, NFR-010
- **Depends**: T-002-01

### T-002-03 - Add causal indicators
- **Status**: done 2026-12-05
- **Goal**: SMA, EMA, ATR, RSI with warmup and causal guarantees.
- **Files**: `packages/engine/src/smart_engine/indicators.py`.
- **Acceptance**: values match hand-computed fixtures; no future bar influences an output.
- **Test**: `tests/unit/engine/test_indicators.py`
- **Requirements**: EN-2, EN-4, EN-8, FR-058
- **Depends**: T-002-01

### T-002-04 - Build the read-only strategy context
- **Status**: done 2026-12-05
- **Goal**: `Context` exposes closed bars, indicators, position, account and clock only.
- **Files**: `packages/engine/src/smart_engine/context.py`, `tests/unit/engine/test_lookahead.py`.
- **Acceptance**: a look-ahead canary raises; `bars(n)` never returns a future bar.
- **Test**: `tests/unit/engine/test_lookahead.py`
- **Requirements**: EN-2, EN-8, FR-058
- **Depends**: T-002-02, T-002-03

### T-002-05 - Implement intents and the order lifecycle
- **Status**: done 2026-12-05
- **Goal**: Open/Modify/Close/Nothing intents and the transition state machine.
- **Files**: `packages/engine/src/smart_engine/{intents,orders}.py`.
- **Acceptance**: illegal transitions raise; every order has a client id and a state trail.
- **Test**: `tests/unit/engine/test_order_lifecycle.py`
- **Requirements**: EN-3, EN-7, FR-058
- **Depends**: T-002-01

### T-002-06 - Implement simulated execution and fill rules
- **Status**: done 2026-12-05
- **Goal**: Bar-close fills, gaps, SL/TP intrabar resolution and `Unknown` handling.
- **Files**: `packages/engine/src/smart_engine/{execution,fill}.py`, `docs/engine/fill-model.md`.
- **Acceptance**: hand-computed fills match; SL wins when both are touched; gaps fill correctly.
- **Test**: `tests/unit/engine/test_fill_model.py`
- **Requirements**: EN-1, EN-2, EN-3, FR-055
- **Depends**: T-002-05

### T-002-07 - Add the cost model
- **Status**: done 2026-12-05
- **Goal**: Spread, commission, swap, slippage and contract-spec math per symbol.
- **Files**: `packages/engine/src/smart_engine/costs.py`.
- **Acceptance**: a known trade reproduces the hand-calculated net P&L exactly.
- **Test**: `tests/unit/engine/test_costs.py`
- **Requirements**: FR-055, EN-4, EN-5
- **Depends**: T-002-01

### T-002-08 - Add sizing, margin and lot rounding
- **Status**: done 2026-12-05
- **Goal**: Risk/fixed sizing modes, margin checks and step/min/max rounding (always down).
- **Files**: `packages/engine/src/smart_engine/sizing.py`.
- **Acceptance**: 0.013 rounds to 0.01; unfunded minimums are rejected, never raised.
- **Test**: `tests/unit/engine/test_sizing.py`
- **Requirements**: EN-5, EN-4, FR-073
- **Depends**: T-002-07

### T-002-09 - Build portfolio, equity and the event stream
- **Status**: done 2026-12-05
- **Goal**: One mutation path for fills; floating P&L; typed events for recorders/runners.
- **Files**: `packages/engine/src/smart_engine/{portfolio,events}.py`.
- **Acceptance**: equity = balance + floating P&L at every event; event order is stable.
- **Test**: `tests/unit/engine/test_portfolio.py`
- **Requirements**: EN-4, EN-7, FR-054
- **Depends**: T-002-06, T-002-07, T-002-08

### T-002-10 - Assemble the deterministic simulator
- **Status**: done 2026-12-05
- **Goal**: Event loop that ties clock, context, strategy, execution and portfolio together.
- **Files**: `packages/engine/src/smart_engine/simulator.py`.
- **Acceptance**: the same fixture run twice produces identical events and trades.
- **Test**: `tests/unit/engine/test_simulator.py`
- **Requirements**: EN-1, EN-7, FR-058
- **Depends**: T-002-04, T-002-09

### T-002-11 - Add property, golden and parity harnesses
- **Status**: done 2026-12-05
- **Goal**: Hypothesis invariants, a stored golden fixture and a replay-vs-backtest harness.
- **Files**: `tests/property/test_engine_invariants.py`, `tests/parity/test_replay_parity.py`.
- **Acceptance**: invariants hold for 10k generated cases; parity fixture has zero diffs.
- **Test**: `tests/property/test_engine_invariants.py`, `tests/parity/test_replay_parity.py`
- **Requirements**: EN-8, FR-058
- **Depends**: T-002-10

### T-002-12 - Enforce the performance budget
- **Status**: done 2026-12-05
- **Goal**: Benchmark one year of M15 data on one symbol and record the result.
- **Files**: `tests/performance/test_backtest_speed.py`, `docs/engine/performance.md`.
- **Acceptance**: < 10 s on the 2 vCPU CI fixture; the measurement is recorded with hardware.
- **Test**: `tests/performance/test_backtest_speed.py`
- **Requirements**: EN-6, NFR-002
- **Depends**: T-002-10
