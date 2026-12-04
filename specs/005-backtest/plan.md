# Implementation Plan: Backtest Product

**Feature**: `005-backtest`
**Status**: Planned
**Constitution**: principles II, III, V, VI, VII

## Technical context

API endpoints under `/api/v1/backtests`; arq jobs in `apps/worker`; artifacts on disk; results and
summaries in PostgreSQL; progress and completion over Redis pub/sub + WebSocket; bot notifications
through the bot service. Frontend uses TanStack Query and Lightweight Charts.

## API

- `POST /backtests` -> validate, coverage-check, limits, cache lookup, enqueue; returns `run_id`
  and `cached=false` or the cached summary.
- `GET /backtests` -> cursor-paginated runs for the current user.
- `GET /backtests/{id}` -> status/progress/summary.
- `POST /backtests/{id}/cancel` -> idempotent cancel.
- `GET /backtests/{id}/result` -> metrics, equity series pointer, heatmap, breakdowns.
- `GET /backtests/{id}/trades` -> cursor-paginated trades.
- `POST /backtests/compare` -> two run ids, metric deltas.
- WebSocket `backtest:{id}` -> progress, done, failed, canceled.

Idempotency: `Idempotency-Key` on POST; repeated key returns the same run. Input schema is strict
(extra fields rejected).

## Cache and artifacts

```
cache_key = sha256(canonical_json({
  strategy_version, params_hash, symbols, timeframe,
  period_from, period_to, initial_balance, leverage,
  costs_model, data_version
}))
```

- `BacktestRun` stores the snapshot, cache key, status, progress, summary JSONB and artifact path.
- Artifacts: `data/artifacts/backtests/<run_id>/{equity.parquet,trades.parquet,events.jsonl.zst}`.
- The result API reads the summary and paginated series; large series are downsampled for charts
  server-side with a documented rule, and the full series remains available.
- Retention: 90 days default; pinned runs are kept (P11 job).

## Worker

- `run_backtest` loads the pinned strategy version, validates its hash, builds the data view,
  replays the engine, writes progress every N bars (time-based, not per bar), and finalizes
  atomically (temp dir -> rename, DB transaction).
- Cancellation sets a Redis flag; the worker checks at bar batches and exits with `canceled`.
- Crashed jobs are retried idempotently; a run cannot be marked done without a complete artifact.
- Limits are enforced at submission (concurrency, daily quota, period) and re-checked at start.

## Result metrics

Compute in one pure module from trades + equity: net profit, return %, max DD, Sharpe, Sortino,
profit factor, expectancy, win rate, avg win/loss, count, avg holding, exposure, monthly returns,
R distribution, long/short, by session and weekday. Formulas live in `docs/engine/metrics.md` and
are unit-tested against hand-computed fixtures. No float for money; ratios may be Decimal/float
with documented rounding for display.

## Frontend screens

- **New**: period chips/custom range, symbols/timeframe, balance/leverage, cost summary, Run.
- **Running**: progress ring, simulated date, mini equity, cancel; survives navigation.
- **Result**: hero net profit, KPI grid, equity+drawdown chart, monthly heatmap, segmented
  Overview/Trades/Analysis, trade rows, price chart markers, share-as-image, compare/save preset.
- **Compare**: overlay chart + metric delta table.

All screens: skeleton, empty, error/offline, reduced motion; fa/en and RTL; 360/430 px.

## Testing

- Unit: cache key stability, metric formulas, downsampling, quota logic.
- Integration: POST -> job -> WS progress -> result; cancel; cache hit; IDOR on every endpoint.
- Worker: crash/retry, cancellation, partial artifact never done.
- Frontend: setup validation, running progress, result rendering, compare, RTL snapshots.
- E2E: onboarding fixture -> run backtest -> result -> compare.
- Performance: API p95 and WS latency measured with a local load script.

## Risks

- Long result payloads: paginate trades and downsample series; never send a full year to the phone.
- Float in metrics: define rounding and keep money exact; display formatting in the UI layer.
- Job duplication: idempotency key + DB unique constraint + worker lease.
- Chart bundle: lazy-load Lightweight Charts; measure the initial bundle.
