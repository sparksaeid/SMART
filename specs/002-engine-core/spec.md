# Feature Specification: Engine Core

**Feature**: `002-engine-core`
**Phase**: P2
**Status**: In progress
**Source**: SRS 10, 11, 12.2, 23; EN-1..EN-8, FR-055, FR-058, NFR-010
**Input**: A deterministic, event-driven execution engine shared by backtest, paper and live.

## Why

The product promise is that a backtest and a live run of the same strategy on the same data
produce the same decisions. That requires one pure engine, one cost model and one order lifecycle.

## User stories

### US-1: Reproducible research (P1)

A user runs the same backtest twice and gets identical trades, equity and metrics, regardless of
when or where the job runs.

**Independent test**: Run a fixed dataset/strategy/params twice; every event and trade is equal.

### US-2: Honest fills and costs (P1)

A backtest reflects spread, commission, swap, slippage and contract specs, and labels those
assumptions instead of showing an unrealistically perfect curve.

**Independent test**: A dataset with a known spread/cost produces the hand-calculated P&L.

### US-3: One path for paper and live (P2)

Paper and live runners drive the same strategy and risk logic with a different clock, data source
and execution adapter; no strategy code changes between modes.

**Independent test**: Replaying the same bars through the live adapter produces the same trades as
the backtest (parity harness).

## Requirements

### Engine

- **EN-1**: The engine MUST be event-driven with `SimClock`/`LiveClock` and
  `Simulated`/`BrokerBacked` execution abstractions.
- **EN-2**: Bar-close decisions MUST be the default; intrabar SL/TP resolution MUST use
  lower-timeframe data when available, otherwise the documented conservative rule (SL before TP
  when both are touched in one bar).
- **EN-3**: Orders MUST follow `intent -> risk_checked -> submitted -> filled|rejected|canceled
  -> managed -> closed`.
- **EN-4**: Money, lots, balances, P&L and equity MUST use `Decimal`/integer minor units; floats
  are allowed only inside indicator math before conversion.
- **EN-5**: Sizing, margin, lot step/min/max and contract specs MUST be applied per symbol.
- **EN-6**: One year of M15 data on one symbol MUST backtest in under 10 s on a 2 vCPU worker.
- **EN-7**: The engine MUST emit typed events (bar, signal, order, fill, equity, risk) for the
  recorder, runner, WebSocket publisher and audit.
- **EN-8**: Property tests MUST prove equity = balance + floating P&L, no negative volume, no
  look-ahead, determinism, and backtest/replay parity.
- **FR-055**: The cost model MUST cover spread (historical or configured), commission, swap,
  slippage and contract specs, and result labels MUST disclose the assumptions.
- **FR-058**: Identical inputs MUST produce identical outputs; randomness is seeded only.
- **NFR-010**: The engine clock MUST be explicit; storage is UTC and display timezone is separate.

## Acceptance scenarios

1. **Given** a fixed candle series, strategy and params, **When** a backtest runs twice, **Then**
   the trade list, equity points and event stream are byte-identical.
2. **Given** a bar where both SL and TP are touched and no lower timeframe exists, **When** the
   position resolves, **Then** the documented conservative rule is applied and logged.
3. **Given** a look-ahead canary strategy that tries to read a future bar, **When** it runs, **Then**
   the engine raises a typed error and the test fails.
4. **Given** a symbol with min lot 0.01 and step 0.01, **When** risk sizing produces 0.013, **Then**
   the engine rounds down to 0.01 and never up.
5. **Given** the parity fixture, **When** the same bars are replayed through the live path,
   **Then** decisions, fills and final equity match the backtest.

## Success criteria

- 100 % deterministic on the golden fixture across two runs and two worker processes.
- Engine/risk/session/news line coverage >= 90 %.
- 1 year of M15 EURUSD backtests in < 10 s on the CI performance fixture (2 vCPU budget).
- Zero look-ahead violations in the canary suite.
- Money math uses no binary float at an order/position/account boundary (static check + tests).

## Out of scope

Real broker connectivity (P6), HTTP/WS transports (P5), UI (P5), strategy authoring/SDK (P3) and
news/session gates (P8) are separate features. The engine exposes the ports they plug into.

## Assumptions and dependencies

- Candle and symbol-spec models are shared with the market-data feature (P4).
- `Decimal` context (precision/rounding) is defined once in `packages/core` and reused.
- The fill model is documented in `docs/engine/fill-model.md` before implementation.
