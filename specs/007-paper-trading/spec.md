# Feature Specification: Paper Trading

**Feature**: `007-paper-trading`
**Phase**: P7
**Status**: Planned
**Source**: SRS 8.7; FR-060..FR-062
**Input**: Run a strategy instance on live market data against a simulated account using the same
engine and cost model, with a clear PAPER badge and a mandatory paper period before live.

## Why

Paper trading is the safe bridge between research and real money. It must be the same code path as
live, so the user learns the real behavior without broker risk.

## User stories

### US-1: Start a paper instance (P1)

A user creates an instance with a virtual balance, starts it, and sees positions/history/equity in
the same screens as live with a PAPER badge.

**Independent test**: Starting a paper instance with live fixture quotes produces trades, equity
and a decisions log; nothing reaches the broker.

### US-2: Control the instance (P1)

The user can start, pause and stop a paper instance; state survives an app restart or worker
restart without duplicating positions.

**Independent test**: Kill the worker mid-run; on restart the instance resumes from persisted state
with no duplicated trades.

### US-3: Qualify for live (P2)

An instance cannot switch to live until it has run in paper for at least `MIN_PAPER_DAYS` and the
user has completed the live checklist; the UI explains what is missing.

**Independent test**: A fresh instance requesting live is refused with the exact remaining days /
checklist items; after the gate, the transition is audited.

## Requirements

- **FR-060**: A paper instance MUST run on live market data with a simulated account and virtual
  balance using the same engine and cost model; no orders reach the broker.
- **FR-061**: Paper positions/history MUST appear in the same screens as live with a clear PAPER
  badge.
- **FR-062**: An instance MUST NOT switch to live before `MIN_PAPER_DAYS` (default 7) of paper run
  and an acknowledged checklist; the UI MUST show the missing requirements.
- **NFR-005**: Worker crashes MUST resume instance state without duplicate positions or trades;
  graceful shutdown is required.
- **SEC-004**: Paper uses the simulated gateway only; it can never access broker trade methods.
- **FR-072**: Per-instance start/pause/stop and a safe stop path MUST exist (shared with live).
- **FR-120**: Position opened/closed and instance paused/stopped notifications MUST be emitted.

## Acceptance scenarios

1. **Given** a paper instance with a virtual balance, **When** it starts on fixture quotes,
   **Then** a position opens per strategy/risk and equity updates in the Mini App.
2. **Given** a paper position, **When** the user views Positions, **Then** it is clearly marked
   PAPER and uses the same row/detail components as live.
3. **Given** a worker restart, **When** the runner resumes, **Then** state and positions match the
   last checkpoint and no duplicate trade exists.
4. **Given** a new instance, **When** the user tries to switch to live, **Then** the API refuses
   with remaining paper days/checklist items and audits the attempt.
5. **Given** `MIN_PAPER_DAYS` satisfied and checklist accepted, **When** the user switches to live,
   **Then** the instance is eligible for the P13 live gates (not automatically trading).

## Success criteria

- Paper and backtest produce identical decisions on the same replay fixture (parity harness).
- A restart test shows zero duplicate trades across three kill/restart cycles.
- The PAPER badge and mode are visible on every relevant screen.
- No paper code path can construct a broker trade gateway.

## Out of scope

Live order execution and reconciliation (P13), real-money risk consent (P13), strategy version
upgrade (P9). Paper uses the same risk/session/news gates from P8 when enabled.

## Assumptions and dependencies

- P2 engine/parity, P3 Smart, P6 simulated gateway and quote source are accepted.
- The quote source for paper may be the MT5 terminal stream or a recorded live feed; the interface
  is the same.
- Instance state storage is durable before the first order is simulated.
