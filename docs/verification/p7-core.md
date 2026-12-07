# Phase 7 verification - Paper trading core (T-007-01..04)

## T-007-01 - Paper instance state and migration

Status: done 2026-12-07
Files: `apps/api/src/smart_api/models/{strategy_instance,paper}.py`,
`migrations/versions/c1a7f3d92e40_paper_trading.py`,
`tests/integration/test_paper_models.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/integration/test_paper_models.py -q` | **3 passed** |
| `uv run pytest -m "not slow"` with local Postgres + Redis | **353 passed, 1 skipped, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (286 source files) |

Behavior notes:

- `strategy_instances` gains `mode` (`paper|live`), `paper_status` (`running|paused|stopped`),
  `virtual_balance` (Numeric 18,8, default 10000), `paper_started_at` and a JSONB `paper_state`.
  Existing rows migrate with safe defaults.
- `paper_events` stores tenant/instance-scoped typed events (`started`, `paused`, `stopped`,
  `decision`, `position_opened`, `position_closed`, `error`) with a JSONB payload.
  `paper_equity_points` stores the recorded balance/equity curve. Both cascade from the user and
  instance; the event index is `(instance_id, created_at)`, the equity index is
  `(instance_id, recorded_at)`.
- The migration upgrades/downgrades between `b7e2c4d91a20` and `c1a7f3d92e40`; tests prove the
  defaults, invalid event type/negative balance rejection and instance cascade.

## T-007-02 - Paper runner lifecycle

Status: done 2026-12-07
Files: `apps/worker/src/smart_worker/paper/lifecycle.py`, `tests/unit/paper/test_lifecycle.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/unit/paper -q` | **9 passed** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass |
| `uv run pytest -m "not slow"` | **362 passed, 1 skipped, 1 deselected** |

Behavior notes:

- `PaperLifecycle` exposes `start`, `pause` and `stop` over a `PaperStore` port. Every write is a
  compare-and-set on the expected status, so a concurrent writer raises `TransitionConflict`
  instead of overwriting state.
- Controls are idempotent for the requested end state (`start` while running, `pause` while paused,
  `stop` while stopped); impossible actions such as pausing a stopped instance raise
  `InvalidTransition`. Starting from pause keeps the original `paper_started_at`.
- Each applied transition carries a `paper_events` type plus an audit action
  (`paper.start|pause|stop`) and a from/to diff for the store to persist atomically.
- Stop flattens the simulated book before the status change: every persisted position requires a
  mark and a close handler, closed records are written to `paper_state.last_flatten`, and the
  position list is emptied. Missing marks or a missing handler raise `FlattenError` with no write.

## T-007-03 - Paper runner on live quotes

Status: done 2026-12-07
Files: `apps/worker/src/smart_worker/paper/runner.py`, `packages/engine/src/smart_engine/simulator.py`,
`tests/integration/test_paper_runner.py`, `tests/unit/engine/test_simulator.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/integration/test_paper_runner.py tests/unit/engine/test_simulator.py -q` | **11 passed** |
| `uv run pytest -m "not slow"` with local Postgres + Redis | **369 passed, 1 skipped, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass |

Behavior notes:

- `PaperRunner` consumes an async quote stream, validates monotonic time through `LiveClock`,
  aggregates quotes into M1..W1 bars (`BarBuilder`) and feeds only fully closed bars to the shared
  `Simulator`. The partial bar is never emitted.
- `Simulator` gained `step(candle)` and `result()`; the existing batch `run()` now uses the same
  per-candle path, and a unit test proves step-by-step replay equals the batch result (events,
  final account and order statuses).
- Bars use quote mid OHLC, the last quote spread and tick count. The runner imports no broker
  module and a test asserts the source contains no `smart_brokers` or `BrokerGateway` reference.
- Fixture quotes produce two FILLED orders and a flat, reconciled account (10000 -> 10018 on the
  rising 30-pip fixture).

## T-007-04 - Paper checkpoint and single-runner lease

Status: done 2026-12-07
Files: `apps/worker/src/smart_worker/paper/{state,runner}.py`,
`apps/api/src/smart_api/models/strategy_instance.py`,
`migrations/versions/d4f1a9c73b20_paper_lease.py`, `tests/integration/test_paper_resume.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/integration/test_paper_resume.py -q` with Postgres | **4 passed** |
| `uv run pytest -m "not slow"` | **373 passed, 1 skipped, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (294 files) |

Behavior notes:

- `PaperCheckpoint` v1 serializes the closed bars, the current partial bar and the last processed
  bar open time. `PaperRunner.export_checkpoint()` is emitted after every closed bar through
  `on_checkpoint`; `restore()` replays the persisted bars through a fresh engine, reloads the
  partial bar and advances the session cursors so replay orders/events are not re-emitted.
- Resume rejects a quote whose bar is at or before the checkpoint and rejects a bar that was
  already processed. The test kills and rebuilds the runner three times across eight bars and
  proves eight unique order ids, zero duplicates and a flat final account.
- `strategy_instances` gains `paper_lease_owner`/`paper_lease_until` (reversible migration
  `d4f1a9c73b20`). `DatabasePaperStateStore` saves `paper_state` only for the lease owner and
  allows takeover after expiry; `PaperLease` wraps acquire/heartbeat/release.
