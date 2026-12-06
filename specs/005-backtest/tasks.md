# Tasks: Backtest Product

**Feature**: `005-backtest`
**Status**: Completed
**Rule**: one task at a time; every API endpoint gets an IDOR test.

### T-005-01 - Add backtest run models and migration
- **Status**: done 2026-12-06
- **Goal**: Run, artifact and idempotency tables with tenant-scoped indexes.
- **Files**: `apps/api/src/smart_api/models/backtest.py`, `migrations/versions/*_backtest.py`.
- **Acceptance**: migration up/down passes; duplicate idempotency key is rejected by a constraint.
- **Test**: `tests/integration/test_backtest_models.py`
- **Requirements**: FR-052, FR-053
- **Depends**: T-001-02

### T-005-02 - Validate the backtest request and build the snapshot
- **Status**: done 2026-12-06
- **Goal**: Strict request schema, instance snapshot, balance/leverage/risk validation.
- **Files**: `apps/api/src/smart_api/schemas/backtest.py`, `apps/api/src/smart_api/services/backtest_preflight.py`.
- **Acceptance**: invalid/extra fields are rejected; the snapshot is immutable and auditable.
- **Test**: `tests/unit/api/test_backtest_schema.py`
- **Requirements**: FR-050, FR-058
- **Depends**: T-003-10, T-005-01

### T-005-03 - Add coverage checks and the cache key
- **Status**: done 2026-12-06
- **Goal**: Refuse uncovered periods and compute the canonical cache key.
- **Files**: `apps/api/src/smart_api/services/backtest_cache.py`.
- **Acceptance**: same inputs -> same key; coverage failure returns available range; no job.
- **Test**: `tests/unit/api/test_backtest_cache.py`, `tests/integration/test_backtest_coverage.py`
- **Requirements**: FR-051, FR-053
- **Depends**: T-004-09, T-005-02

### T-005-04 - Enforce quotas and concurrency
- **Status**: done 2026-12-06
- **Goal**: Per-user concurrent runs, max period, daily quota and admin overrides.
- **Files**: `apps/api/src/smart_api/services/backtest_limits.py`.
- **Acceptance**: the third concurrent run is queued/rejected per config; quota resets daily UTC.
- **Test**: `tests/unit/api/test_backtest_limits.py`
- **Requirements**: FR-057
- **Depends**: T-005-01

### T-005-05 - Add the arq backtest job with progress
- **Status**: done 2026-12-06
- **Goal**: Replay the engine, emit time-based progress and finalize atomically.
- **Files**: `apps/worker/src/smart_worker/jobs/backtest.py`.
- **Acceptance**: progress is monotonic; a crash never leaves a done run; finalize is atomic.
- **Test**: `tests/integration/test_backtest_job.py`
- **Requirements**: FR-052, NFR-002
- **Depends**: T-005-03, T-005-04, T-002-10

### T-005-06 - Compute result metrics
- **Status**: done 2026-12-06
- **Goal**: The full FR-054 metric set from trades/equity with documented formulas.
- **Files**: `packages/engine/src/smart_engine/metrics.py`, `docs/engine/metrics.md`.
- **Acceptance**: a hand-computed fixture matches every metric to the documented rounding.
- **Test**: `tests/unit/engine/test_metrics.py`
- **Requirements**: FR-054
- **Depends**: T-002-10

### T-005-07 - Write equity/trade artifacts
- **Status**: done 2026-12-06
- **Goal**: Versioned Parquet artifacts + summary JSON, with a manifest and retention metadata.
- **Files**: `apps/worker/src/smart_worker/artifacts.py`.
- **Acceptance**: artifact round-trip is exact; a missing file fails the run; schema is versioned.
- **Test**: `tests/integration/test_backtest_artifacts.py`
- **Requirements**: FR-053, FR-054
- **Depends**: T-005-05, T-005-06

### T-005-08 - Add cancel, retry and idempotency
- **Status**: done 2026-12-06
- **Goal**: Cancel via Redis flag, idempotent POST, safe retry after crash.
- **Files**: `apps/worker/src/smart_worker/jobs/backtest.py`, `apps/api/src/smart_api/services/backtest_service.py`.
- **Acceptance**: cancel stops within one batch; retry does not duplicate trades; repeated POST
  returns the same run.
- **Test**: `tests/integration/test_backtest_cancel.py`
- **Requirements**: FR-052, NFR-005
- **Depends**: T-005-05

### T-005-09 - Add the WebSocket progress channel
- **Status**: done 2026-12-06
- **Goal**: Auth'd `backtest:{id}` channel with heartbeat and reconnect.
- **Files**: `apps/api/src/smart_api/ws/backtest.py`.
- **Acceptance**: progress arrives < 1 s from the worker event; a foreign user is rejected.
- **Test**: `tests/integration/test_ws_backtest.py`
- **Requirements**: FR-052, NFR-002
- **Depends**: T-005-05

### T-005-10 - Send completion notifications
- **Status**: done 2026-12-06
- **Goal**: Localized done/failed bot messages with a deep link; respect preferences.
- **Files**: `apps/worker/src/smart_worker/jobs/notify.py`, `apps/bot/src/smart_bot/notifications.py`.
- **Acceptance**: completion sends once; quiet hours defer; a disabled type sends nothing.
- **Test**: `tests/integration/test_backtest_notifications.py`
- **Requirements**: FR-052, FR-120, FR-121
- **Depends**: T-005-07, T-001-10

### T-005-11 - Expose the result and trade APIs
- **Status**: done 2026-12-06
- **Goal**: Paginated results/trades with server-side downsampling and clear metadata.
- **Files**: `apps/api/src/smart_api/routers/backtests.py`.
- **Acceptance**: result matches the artifact; trades paginate; another user gets 404.
- **Test**: `tests/integration/test_backtest_api.py`
- **Requirements**: FR-054, SEC-005
- **Depends**: T-005-07

### T-005-11b - Expose submit, list, status and cancel APIs
- **Status**: done 2026-12-06
- **Goal**: Wire the existing preflight/limits/cache/idempotency services into `/backtests`
  endpoints (POST, list, status, cancel) and enqueue the arq job.
- **Files**: `apps/api/src/smart_api/routers/backtests.py`, `apps/api/src/smart_api/services/backtest_submit.py`.
- **Acceptance**: POST returns queued or an explained limit/coverage error; list is cursor-paginated;
  another user gets 404; cancel is idempotent.
- **Test**: `tests/integration/test_backtest_submit_api.py`
- **Requirements**: FR-050, FR-051, FR-052, FR-057, SEC-005
- **Depends**: T-005-03, T-005-04, T-005-08, T-005-11

### T-005-11c - Persist and publish the backtest job lifecycle
- **Status**: done 2026-12-06
- **Goal**: A sync DB repository that claims queued runs, persists monotonic progress and
  verifies artifacts before finalizing, with Redis progress events; add `simulated_at`.
- **Files**: `apps/worker/src/smart_worker/jobs/repository.py`, `.../artifacts.py`,
  `migrations/versions/*_simulated_at.py`, `tests/integration/test_backtest_repository.py`.
- **Acceptance**: progress is monotonic; finalize writes artifact rows and the summary once;
  a missing or tampered artifact never marks a run done; failed/canceled are terminal.
- **Test**: `tests/integration/test_backtest_repository.py`
- **Requirements**: FR-052, FR-053, NFR-005
- **Depends**: T-005-07, T-005-11b

### T-005-11d - Run the real strategy over stored candles
- **Status**: done 2026-12-06
- **Goal**: Build the executor from the snapshot (verified strategy code, Parquet candles,
  paper symbol spec), extract trades/equity, compute metrics, write artifacts and add the arq
  worker bootstrap with progress/cancel wiring.
- **Files**: `apps/worker/src/smart_worker/jobs/executor.py`, `.../jobs/trades.py`,
  `apps/worker/src/smart_worker/main.py`, `packages/marketdata/src/smart_marketdata/specs.py`.
- **Acceptance**: the golden Smart fixture yields the expected trades and metrics; an enqueued
  run progresses over Redis, finalizes once and cancels within one batch.
- **Test**: `tests/integration/test_backtest_worker.py`
- **Requirements**: FR-052, FR-053, FR-054, NFR-005
- **Depends**: T-005-11c, T-004-09, T-003-09

### T-005-12 - Build the new-backtest screen
- **Status**: done 2026-12-06
- **Goal**: Period chips/custom range, symbols/timeframe, balance/leverage, cost summary, Run.
- **Files**: `apps/web/src/features/backtest/NewBacktest.tsx`, `.../useBacktestForm.ts`.
- **Acceptance**: invalid ranges/limits are explained; submit shows queued state; RTL passes.
- **Test**: `apps/web/src/features/backtest/NewBacktest.test.tsx`
- **Requirements**: FR-050, UX-011
- **Depends**: T-005-02, T-003-11, T-005-11b

### T-005-13 - Build the running screen
- **Status**: done 2026-12-06
- **Goal**: Progress ring, simulated date, mini equity, ETA and cancel.
- **Files**: `apps/web/src/features/backtest/RunningBacktest.tsx`.
- **Acceptance**: progress updates over WS; cancel is confirmed; leaving/reopening resumes state.
- **Test**: `apps/web/src/features/backtest/RunningBacktest.test.tsx`
- **Requirements**: FR-052, UX-007
- **Depends**: T-005-09, T-005-12, T-005-11b, T-005-11c, T-005-11d

### T-005-13a - Stream per-bar equity previews
- **Status**: done 2026-12-06
- **Goal**: Emit the running equity in progress messages so the running screen can draw a live
  sparkline; keep progress monotonic and simulated dates.
- **Files**: `packages/engine/src/smart_engine/simulator.py`,
  `apps/worker/src/smart_worker/jobs/backtest.py`, `.../jobs/repository.py`, `.../jobs/executor.py`.
- **Acceptance**: each progress event carries equity at that bar; the artifact still reconciles
  with the final equity; no extra progress events.
- **Test**: `tests/integration/test_backtest_worker.py`, `tests/integration/test_backtest_repository.py`.
- **Requirements**: FR-052, FR-054
- **Depends**: T-005-11d

### T-005-14 - Build the result overview and equity chart
- **Status**: done 2026-12-06
- **Goal**: Hero, KPI grid, equity/drawdown chart, monthly heatmap and the Overview tab backed by
  the result API.
- **Files**: `apps/web/src/features/backtest/result/*`.
- **Acceptance**: every number matches the API; the chart uses tokens and a crosshair; empty/error
  states exist.
- **Test**: `apps/web/src/features/backtest/result/overview.test.tsx`
- **Requirements**: FR-054, UX-012, UX-008, UX-009
- **Depends**: T-005-11, T-001-08

### T-005-14b - Build trades and analysis tabs
- **Status**: done 2026-12-06
- **Goal**: Trades tab with cursor pagination plus long/short, weekday/session and R breakdowns.
- **Files**: `apps/web/src/features/backtest/result/{TradesTab.tsx,AnalysisTab.tsx}`.
- **Acceptance**: trades paginate, breakdown numbers match the summary, and empty states render.
- **Test**: `apps/web/src/features/backtest/result/details.test.tsx`
- **Requirements**: FR-054, UX-009
- **Depends**: T-005-14

### T-005-14c - Add price markers and the candles endpoint
- **Status**: done 2026-12-06
- **Goal**: A candles endpoint for a finished run plus an SVG price chart with entry/exit markers.
- **Files**: `apps/api/src/smart_api/routers/backtests.py`, `.../result/PriceChart.tsx`,
  `.../result/PriceSection.tsx`.
- **Acceptance**: markers match the trade list; a foreign run gets 404; the chart is tokenized.
- **Test**: `tests/integration/test_backtest_api.py`,
  `apps/web/src/features/backtest/result/price.test.tsx`.
- **Requirements**: FR-054, SEC-005
- **Depends**: T-005-14b, T-005-11

### T-005-14d - Share the result as an image
- **Status**: done 2026-12-06
- **Goal**: Draw a branded share card with the headline metrics and use Web Share, falling back to
  a PNG download.
- **Files**: `apps/web/src/features/backtest/result/share.ts`, `.../result/ShareButton.tsx`.
- **Acceptance**: the card contains net profit, return, drawdown, win rate and trades; canceling
  share is a no-op; unsupported browsers download.
- **Test**: `apps/web/src/features/backtest/result/share.test.ts`
- **Requirements**: FR-054
- **Depends**: T-005-14

### T-005-15 - Add the compare API
- **Status**: done 2026-12-07
- **Goal**: Two owned done runs return their summaries and metric deltas.
- **Files**: `apps/api/src/smart_api/routers/backtests.py`, `.../services/backtest_compare.py`.
- **Acceptance**: deltas match the stored summaries; duplicate/foreign/unfinished runs are rejected.
- **Test**: `tests/integration/test_backtest_compare_api.py`
- **Requirements**: FR-056
- **Depends**: T-005-11

### T-005-15b - Build the compare screen
- **Status**: done 2026-12-07
- **Goal**: Pick two done runs, overlay their equity and show a delta table.
- **Files**: `apps/web/src/features/backtest/result/Compare.tsx`, `.../result/compare.test.tsx`.
- **Acceptance**: the overlay and deltas match the API at 360 px in fa/en.
- **Test**: `apps/web/src/features/backtest/result/compare.test.tsx`
- **Requirements**: FR-056, UX-009
- **Depends**: T-005-15, T-005-14

### T-005-15c - Add the Playwright smoke
- **Status**: done 2026-12-07
- **Goal**: Setup -> result -> compare with intercepted API fixtures at 360 px in fa/en.
- **Files**: `apps/web/e2e/backtest.spec.ts`, `apps/web/playwright.config.ts`.
- **Acceptance**: the flow passes in both languages with no console errors.
- **Test**: `apps/web/e2e/backtest.spec.ts`
- **Requirements**: FR-056, NFR-002
- **Depends**: T-005-15b
