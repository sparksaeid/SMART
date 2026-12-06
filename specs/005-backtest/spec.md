# Feature Specification: Backtest Product

**Feature**: `005-backtest`
**Phase**: P5
**Status**: In progress
**Source**: SRS 8.6, 16.5, 17, 23; FR-050..FR-058
**Input**: The user-facing backtest flow: configure a run, watch progress, inspect professional
results, compare runs and respect quotas/caching.

## Why

Backtesting is the first complete product loop and the main trust builder. It must be fast,
honest about data/costs and look like a premium research tool, not a chart dump.

## User stories

### US-1: Run a backtest from a clear setup (P1)

A user picks an instance/strategy, symbols, an allowed timeframe, a date range (quick chips or
custom), balance, leverage and risk settings, sees the data/cost summary and submits.

**Independent test**: A valid request queues a job; an out-of-coverage or over-quota request is
rejected with a clear message.

### US-2: Follow progress and leave safely (P1)

The user sees percent, the simulated date, a building equity curve and an ETA; they can cancel,
leave the app and receive a bot notification on completion.

**Independent test**: Progress reaches 100 %, cancel stops the job, and a closed Mini App still
gets a localized notification.

### US-3: Read professional results (P1)

The result screen shows the equity curve with drawdown, KPIs, monthly heatmap, trade list, price
chart with markers, distributions and long/short, session and weekday breakdowns, with the cost
and data assumptions labelled.

**Independent test**: A known fixture produces hand-computed metrics and the saved artifact matches
the API response.

### US-4: Compare and cache (P2)

An identical request returns instantly from cache; two runs can be overlaid with metric deltas;
per-user concurrency, period length and daily quota are enforced.

**Independent test**: The same cache key returns the stored result; the second concurrent request
is queued or rejected per the limit; the compare screen shows correct deltas.

## Requirements

- **FR-050**: The user MUST select instance/strategy+params, symbols, an allowed timeframe, a date
  range (1M/3M/6M/1Y/YTD/custom), initial balance (default 10 000), leverage and risk settings.
- **FR-052**: Submission MUST queue a job with live progress (percent, simulated date, ETA) over
  WebSocket, be cancelable, and send a bot notification on completion.
- **FR-053**: Results MUST be cached by `hash(strategy_version, params, symbols, timeframe,
  period, costs_model, data_version)`; an identical request returns instantly.
- **FR-054**: Results MUST include equity + drawdown, net profit, return %, max DD, Sharpe,
  Sortino, profit factor, expectancy, win rate, avg win/loss, trade count, avg holding time,
  exposure, monthly heatmap, trade list, price chart markers, R distribution, long/short and
  session/weekday breakdowns.
- **FR-056**: Compare mode MUST overlay two runs and show metric deltas.
- **FR-057**: Per-user concurrent runs (default 2), max period (default 5 years) and daily quota
  (default 30) MUST be enforced and admin-configurable.
- **FR-058**: Identical inputs MUST produce identical results (defined in engine core).
- **NFR-002**: Non-job API p95 < 300 ms; WebSocket updates < 1 s from the source event.
- **UX-012**: Charts MUST follow the design-system chart specification (tokens, draw-in, crosshair,
  colorblind-safe option).
- **UX-007, UX-008, UX-009**: Loading skeletons, empty states and error/offline states are required
  on every backtest screen.

## Acceptance scenarios

1. **Given** a valid setup and enough data, **When** the user taps Run, **Then** a queued run
   appears with a cache key, progress starts and a cancel control is available.
2. **Given** a request outside data coverage, **When** submitted, **Then** the API returns 422 with
   `available_from/available_to` and no job is queued.
3. **Given** an identical previous run, **When** submitted again, **Then** the cached result is
   returned without a worker job and the UI says so.
4. **Given** a completed run, **When** the result screen opens, **Then** every KPI and chart matches
   the stored artifact and the cost/data labels are visible.
5. **Given** two completed runs, **When** Compare is opened, **Then** the overlay and deltas match
   the stored summaries.
6. **Given** a user already running two jobs, **When** they submit a third, **Then** it is queued or
   rejected with the configured limit, never silently run.

## Success criteria

- A one-year M15 single-symbol run completes within the P2 performance budget.
- Cache hit rate and response time are measured; an identical request returns in < 300 ms.
- Result numbers reconcile with the engine's recorded trades to the last decimal.
- The result screen passes the SRS 16 anti-slop review at 360/430 px, fa/en, dark/light.
- Cancel leaves no orphan worker or partial artifact marked as done.

## Out of scope

Paper/live execution (P7/P13), strategy version upgrade flow (P9), admin analytics (P10),
parameter optimisation/sweeps (not in 1.0.0).

## Assumptions and dependencies

- P2 engine and P3 Smart/golden fixture are accepted.
- P4 data coverage and `data_version` are available.
- P1 design system, auth, notifications and WebSocket auth are accepted.
- The initial balance is explicit per run; no hidden default in the result.
