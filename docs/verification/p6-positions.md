# Phase 6 verification - Positions and live data

## T-006-10 - Positions and equity WebSocket

Status: done 2026-12-07
Files: `apps/api/src/smart_api/ws/account.py`,
`apps/api/src/smart_api/schemas/account_stream.py`,
`apps/api/src/smart_api/services/account_stream.py`,
`apps/web/src/features/positions/usePositions.ts`,
`tests/integration/test_ws_account.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/integration/test_ws_account.py -q` | **3 passed** |
| `npm --prefix apps/web run test` | **94 passed** (3 new hook tests) |
| `uv run pytest -m "not slow"` with local Postgres + Redis | **331 passed, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (269 source files) |
| `npm --prefix apps/web run lint` / `typecheck` / `build` / `format:check` | pass |

Behavior notes:

- `GET /api/v1/ws/accounts/{id}?token=...` verifies the JWT, loads an active user and filters the
  account by both id and user. Invalid/expired tokens close with 4401, foreign accounts with 4404,
  before accepting the socket.
- The server sends an `account` payload (balance, equity, margin, free margin, floating P/L,
  currency, leverage, trade flag and positions with live prices/SL/TP/P&L) every 0.75 s by default,
  a heartbeat every 15 s, and answers `ping` with `pong`. A provider failure sends `unavailable`
  instead of closing, so the UI can keep the last good snapshot visible.
- `AccountStreamProvider` is the seam for the persistent terminal. The default provider is
  `UnavailableAccountStream`; T-006-10b wires the supervisor/gateway and the real demo check.
- `usePositions` opens the socket, parses account frames, sends a 15 s ping, and reconnects with
  1 s -> 15 s exponential backoff; malformed frames are ignored and unmount closes the socket.
  It is ready for the positions/detail screens in T-006-11/T-006-12.

## T-006-11 - History filters and CSV export

Status: done 2026-12-07
Files: `apps/api/src/smart_api/routers/history.py`,
`apps/api/src/smart_api/services/history.py`,
`apps/web/src/features/history/{HistoryScreen,client,types}.tsx`,
`tests/integration/test_history_api.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/integration/test_history_api.py -q` | **2 passed** |
| `npm --prefix apps/web run test` | **97 passed** (3 new history tests) |
| `uv run pytest -m "not slow"` with local Postgres + Redis | **333 passed, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (273 source files) |
| `npm --prefix apps/web run lint` / `typecheck` / `build` / `format:check` | pass |

Behavior notes:

- `GET /accounts/{id}/history` is tenant-scoped and filters by date range, canonical symbol, side,
  result (win/loss/breakeven) and source (smart/manual/unknown), newest first. Keyset pagination
  uses a base64 cursor of `(closed_at, deal_id)` and a 1-200 limit; a malformed cursor is 422.
- `GET /accounts/{id}/history/export` applies the same filters, writes an exact UTF-8 BOM CSV with
  deal/position/symbol/side/volume/price/profit/commission/swap/entry/source/result/closed_at and
  sets an attachment filename. Foreign accounts are 404 on both endpoints.
- The Mini App history screen has date/symbol/side/result/source controls, a load-more fallback plus
  an IntersectionObserver sentinel for infinite scroll, result badges, signed P/L, and a CSV
  download. Loading/empty/error/export-error states are localized in fa/en.
- `HistoryProvider` is the seam for the terminal-backed deal source; the default returns an empty
  page until T-006-10b wires the persistent gateway. The API/CSV contract is already exact and
  tenant-safe.

## T-006-12 - Position detail chart

Status: done 2026-12-07
Files: `apps/web/src/features/positions/{PositionDetail,types}.tsx`,
`apps/web/src/features/positions/PositionDetail.test.tsx`.

Evidence:

| Check | Result |
|-------|--------|
| `npm --prefix apps/web run test` | **101 passed** (4 new position-chart tests) |
| `uv run pytest -m "not slow"` with local Postgres + Redis | **333 passed, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (273 source files) |
| `npm --prefix apps/web run lint` / `typecheck` / `build` / `format:check` | pass |

Behavior notes:

- The SVG chart draws OHLC candles, entry and current-price markers, dashed SL/TP lines and
  localized entry/current/SL/TP values. Prices keep the source precision (2-5 decimals) so FX and
  metals are both readable; the chart itself stays LTR inside an RTL page while the surrounding
  labels use logical properties.
- The timeline shows the open time, last candle time and a localized duration; the header shows
  side, volume and floating P/L. Missing candles render an explicit empty state.
- `useReducedMotionPreference` is exposed as `data-reduced-motion`; the chart has no animation, so
  the reduced-motion path is a no-op rather than a hidden animation.
- The chart is a pure component over `position + candles`; the account candles endpoint and
  persistent feed land with T-006-10b. Tests pin the exact marker prices and LTR/RTL behavior.

## T-006-13 - Account statistics

Status: done 2026-12-07
Files: `packages/engine/src/smart_engine/account_stats.py`,
`apps/web/src/features/stats/{AccountStats,types}.tsx`,
`tests/unit/engine/test_account_stats.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/unit/engine/test_account_stats.py -q` | **4 passed** |
| `npm --prefix apps/web run test` | **104 passed** (3 new stats tests) |
| `uv run pytest -m "not slow"` with local Postgres + Redis | **337 passed, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (275 source files) |
| `npm --prefix apps/web run lint` / `typecheck` / `build` / `format:check` | pass |

Behavior notes:

- `compute_account_stats` takes engine `Trade` rows and a UTC `now`; it returns today/week/month
  P/L, total/wins/losses/breakeven, win rate, profit factor, average R, peak-to-trough max
  drawdown, best/worst trade and a daily calendar. Ratios are quantized to four decimals; profit
  factor and average R are `None` when undefined; an empty set returns zeros.
- Week starts Monday UTC and month starts on the first UTC day. The calendar groups by exit date,
  sums exactly to the same P/L and is sorted; the test asserts every hand-computed value and the
  calendar reconciliation.
- The fa/en stats screen renders the KPI cards, a 7-column daily heatmap for a chosen month with
  localized day labels and an accessible cell label, and the win/loss/break-even summary. The
  component is pure over the stats payload; the API/E2E wiring lands with T-006-16.

## T-006-10b - Persistent stream wiring

Status: done 2026-12-07 (wiring; real demo check pending owner credentials)
Files: `apps/api/src/smart_api/services/account_stream.py`,
`tests/integration/test_account_stream_wiring.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/integration/test_account_stream_wiring.py -q` | **3 passed** |
| `uv run pytest -m "not slow"` with local Postgres + Redis | **348 passed, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (281 source files) |

Behavior notes:

- `SupervisorAccountStream` keeps one `TerminalSpec`/bridge channel/gateway per account. It starts
  the terminal through the supervisor, connects the private bridge, logs in, reads account and
  positions, and maps them to `AccountUpdate` (equity/floating P/L and live position rows).
- A bridge failure drops the session, closes the channel and stops the terminal; the next read
  starts a fresh one. `stop(account_id)` is the deletion terminator and ignores unknown/non-UUID
  ids. The test proves the position mapping, the active-terminal count and cleanup on stop/failure.
- The WebSocket endpoint decrypts the stored investor credentials per connection and passes them to
  the provider; missing/corrupt credentials produce an `unavailable` frame rather than a crash.
- The real Aron demo stream and 07b validation check are still pending owner credentials; the
  fake-bridge tests cover the lifecycle without pretending a live terminal ran.
