# Phase 8 verification - Emergency stop and evidence gate (T-008-12)

Status: done 2026-12-08
Files: `apps/api/src/smart_api/services/emergency.py`,
`apps/api/src/smart_api/{routers/instances,schemas/instance}.py`,
`apps/web/src/features/instances/{EmergencyStop,PaperDetail}.tsx`,
`tests/integration/test_emergency_stop.py`, `apps/web/src/features/instances/EmergencyStop.test.tsx`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/integration/test_emergency_stop.py -q` | **1 passed** |
| `uv run pytest -m "not slow"` | **459 passed, 1 skipped, 1 deselected** |
| `npm --prefix apps/web run test -- --run` | **123 passed** |
| `npm --prefix apps/web run e2e` | **16 passed** |
| ruff / format / mypy / ESLint / tsc / build / Prettier / i18n | pass (846 keys) |

Behavior notes:

- `POST /instances/{id}/emergency-stop` requires `confirmed=true` and `hold_ms >= 1200`; shorter or
  unconfirmed requests are rejected with 422. The tenant-scoped row lock returns 404 for another
  user's instance and is idempotent for a stopped instance.
- The endpoint pauses immediately, writes `paper_state.emergency_stop` (mode, time,
  `flatten_requested`), sets the risk-pause marker/reason, inserts a paused paper event, writes an
  `instance.emergency_stop` audit row and emits the critical `instance_stopped` notification.
- `EmergencyStop` is always present on the paper detail screen. It shows a 1.2 s hold progress bar,
  cancels on release/leave, supports keyboard hold, then offers "Pause and flatten" or "Pause only"
  in a deliberate dialog. The state response is merged into the screen; errors stay visible.
- P8 gate: T-008-01..12 complete. Remaining product wiring (persisted per-instance risk/session/news
  settings and worker consumption of `flatten_requested`) is recorded as Q24 and does not affect
  the release flag; deployment remains blocked until `v1.0.0`.

## Phase 8 gate

| Check | Result |
|-------|--------|
| Backend | 459 passed, 1 skipped, 1 deselected |
| Frontend | 123 passed |
| E2E | 16 passed (accounts, backtest, paper; fa/en, dark/light) |
| Static gates | ruff, mypy, ESLint, tsc, build, Prettier, i18n (846 keys), traceability |
| Deployment | not deployed; trading flag false |
