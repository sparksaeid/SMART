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

## T-006-10b - Persistent stream wiring

Status: pending
The transport and hook are complete; the production provider must keep one terminal/gateway per
monitored account, restart on loss and stop it on delete. The real demo check needs owner
credentials.
