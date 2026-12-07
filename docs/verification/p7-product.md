# Phase 7 verification - Paper trading product (T-007-05..08)

## T-007-05 - Shared paper trades and equity

Status: done 2026-12-07
Files: `apps/worker/src/smart_worker/paper/recorder.py`,
`apps/api/src/smart_api/models/{trade,paper}.py`,
`migrations/versions/e5c2b8d41f30_shared_trades_equity.py`,
`tests/integration/test_paper_recording.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/integration/test_paper_recording.py -q` with Postgres | **1 passed** |
| `uv run pytest -m "not slow"` | **374 passed, 1 skipped, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (298 files) |

Behavior notes:

- New shared `trades` table follows SRS 8.2 (instance, account, source, ticket, side, volume,
  open/close prices and times, commission, swap, profit, tags) with source/volume/side checks and
  tenant/instance indexes. `paper_equity_points` is renamed to `equity_points` and gains a
  `paper|live` source plus a unique `(instance_id, recorded_at, source)` upsert key.
- `PaperRecorder` inserts an open trade on the entry fill, closes it on the opposite fill with
  commission/swap-adjusted P/L and writes one equity point per closed bar. Entry replay is keyed by
  `ticket`; closed rows keep the exit order in `tags.close_ticket`, so replaying a session is
  idempotent (replayed test keeps 4 trades and 8 points).
- Integration evidence: four round trips across four restarted sessions persist with source
  `paper`, equity matches the final simulated snapshot, and summed profit equals
  `final_balance - 10000` to 5 dp.
- `shortcut:` scale-in and partial closes raise `RecorderError`; v1 strategies close the full
  simulated position.

## T-007-06 - Paper control and events API

Status: done 2026-12-07
Files: `apps/api/src/smart_api/{routers/instances,schemas/instance,services/paper}.py`,
`tests/integration/test_paper_api.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/integration/test_paper_api.py tests/integration/test_instances_api.py -q` | **4 passed** |
| `uv run pytest -m "not slow"` | **376 passed, 1 skipped, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (300 files) |

Behavior notes:

- `POST /instances/{id}/start|pause|stop` uses a row lock and a tenant-scoped lookup; another user
  receives 404. Repeating the same target state returns the current state without a duplicate event
  or audit row; illegal actions (pause after stop) return 409. Start sets the instance active,
  preserves the first `paper_started_at` on pause/resume and rejects a non-paper mode or a
  non-positive virtual balance.
- `GET /instances/{id}/events` returns the newest 50 (max 200) `paper_events` with the stored type
  and payload plus a message localized at read time in fa/en (query override or the user's
  language). `GET /instances/{id}` now exposes mode, paper status, virtual balance and start time.
- `shortcut:` the API records the stop request; the worker runtime owns flattening the simulated
  book (T-007-02 lifecycle).

## T-007-07 - Paper instance WebSocket

Status: done 2026-12-07
Files: `apps/api/src/smart_api/{ws/instance,services/instance_stream,schemas/instance_stream}.py`,
`packages/core/src/smart_core/config.py`, `tests/integration/test_ws_instance.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/integration/test_ws_instance.py -q` | **2 passed** |
| `uv run pytest -m "not slow"` | **378 passed, 1 skipped, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (304 files) |

Behavior notes:

- `GET /ws/instances/{id}?token=...` authenticates the JWT, rejects inactive/missing users with
  4401 and foreign instances with 4404, then accepts and sends a full `instance` snapshot
  immediately and every `instance_stream_interval_seconds` (default 0.5 s).
- Snapshot includes mode/status/paper status, virtual balance, latest equity/balance from
  `equity_points`, open positions from `trades` and the latest 10 localized decisions from
  `paper_events`. Reconnect receives the current snapshot immediately; `ping` returns `pong`.
- No broker, terminal or credential path is touched; queries are tenant-scoped on every cycle.

## T-007-08 - Paper instance UI

Status: done 2026-12-07
Files: `apps/web/src/features/instances/{PaperDetail,Controls,Decisions,client,useInstanceStream,types}.tsx`,
`apps/web/src/app/pages/PaperInstancePage.tsx`, `apps/web/src/app/router.tsx`,
`apps/web/src/locales/{en,fa}.json`, `apps/web/src/features/strategies/InstanceSetup.tsx`.

Evidence:

| Check | Result |
|-------|--------|
| `npm --prefix apps/web run test -- --run` | **108 passed** (4 new paper UI tests) |
| `npm --prefix apps/web run lint` / `typecheck` / `build` / `format:check` | pass |
| `python scripts/check_i18n_keys.py` | pass (705 keys) |
| Backend unchanged | 378 passed, 1 skipped, 1 deselected |

Behavior notes:

- `/instances/:id` shows a persistent PAPER pill, run status, equity/balance, symbol/timeframe/position counts, the simulated-account notice and the open positions from the stream.
- `useInstanceStream` mirrors the account stream pattern: token auth, bounded exponential reconnect, 15 s ping and the latest snapshot on reconnect. REST detail/events load first so the screen is useful before the socket opens; a warning appears while reconnecting.
- Start/pause/stop each open a modal confirmation with action-specific copy; the request is disabled while busy and failures stay in the dialog. Starting from pause reuses the backend's resume path. The setup flow now navigates straight to the new instance.
- All copy is in fa/en (705 keys) with logical spacing/align classes, so RTL and LTR use the same component tree.
