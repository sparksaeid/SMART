# Phase 6 verification - Accounts

## T-006-07 - Account wizard and validation API

Status: done 2026-12-07
Files: `apps/api/src/smart_api/routers/accounts.py`,
`apps/api/src/smart_api/schemas/account.py`,
`apps/api/src/smart_api/services/broker_accounts.py`,
`apps/web/src/features/accounts/*`, `apps/web/src/design/primitives/TextField.tsx`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/integration/test_account_create.py -q` | **6 passed** |
| `uv run pytest -m "not slow"` with local Postgres + Redis | **322 passed, 1 deselected** |
| `npm --prefix apps/web run test` | **83 passed** (4 new account-wizard tests) |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (261 source files) |
| `npm --prefix apps/web run lint` / `typecheck` / `build` / `format:check` | pass |

Behavior notes:

- `POST /api/v1/accounts/validate` logs in through the injected `AccountValidator`, returns only a
  masked login plus balance/equity/margin/leverage/currency and never writes. `POST
  /api/v1/accounts` repeats validation before saving, enforces `MAX_ACCOUNTS_PER_USER` first, then
  encrypts the login and investor password with AAD `account:<id>`. The database contains two
  envelopes and no plaintext; the response carries only the masked login.
- Auth failure maps to `422 broker_auth`, timeout to `504 broker_timeout`, unavailable terminal to
  `503 broker_unavailable`, the account cap to `409 account_limit`, and the per-user validation
  window to `429 rate_limited`. The rate limiter is Redis-backed (5/min by default) and fails open
  only on a Redis outage, matching the existing middleware policy. The default
  `MAX_ACTIVE_TERMINALS` is now 3 to match the measured VPS capacity.
- `AccountValidator` is the seam for production. The default `UnavailableAccountValidator` returns
  `503 broker_unavailable`; T-006-07b wires the supervisor-backed one-shot terminal login. Tests
  inject a deterministic validator, so this task proves the API, encryption, limits and UI without
  pretending a real terminal is running.
- The Mini App wizard is a two-step flow: broker + investor credentials -> verified summary ->
  save -> success. It maps every API code to a localized fa/en message, disables double submits,
  keeps account numbers/passwords LTR in RTL layouts, and adds the reusable `TextField` primitive.
- Account creation writes an `account.created` audit entry with broker/server/masked login only.

## T-006-07b - Supervisor-backed validation wiring

Status: done 2026-12-07 (wiring; real demo check pending owner credentials)
Files: `apps/api/src/smart_api/services/account_validation.py`, `brokers.yaml`,
`packages/core/src/smart_core/config.py`,
`tests/integration/test_account_validation_wiring.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/integration/test_account_validation_wiring.py -q` | **2 passed** |
| `uv run pytest -m "not slow"` with local Postgres + Redis | **324 passed, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (263 source files) |

Behavior notes:

- `SupervisorAccountValidator` allocates a private port, starts one terminal through the existing
  `TerminalSupervisor`, connects `SocketBridgeChannel`/`BridgeMt5Client`/`Mt5MonitorGateway`,
  logs in with the investor password, reads the account and always stops the terminal in `finally`.
  Auth failures propagate as `AuthError`, so the API keeps the `422 broker_auth` mapping.
- `supervisor_validator(settings, launcher=...)` builds the supervisor from the configured terminal
  cap and loads `brokers.yaml`; the Aron entry now maps `EURUSD` <-> `EURUSD.`. The deployment
  launcher still supplies the Xvfb/MT5 wrapper command.
- The fake-bridge test proves start -> initialize -> account -> shutdown -> stop and the cleanup
  path on auth failure. A real Aron demo check is pending owner credentials; no credential is
  stored in the repository.

## T-006-08 - Account list and detail

Status: done 2026-12-07
Files: `apps/api/src/smart_api/routers/accounts.py`,
`apps/web/src/features/accounts/{AccountsList,AccountDetail}.tsx`,
`apps/web/src/app/pages/{AccountsPage,AccountDetailPage}.tsx`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/integration/test_account_list.py -q` | **2 passed** |
| `npm --prefix apps/web run test` | **89 passed** (6 new list/detail tests) |
| `uv run pytest -m "not slow"` with local Postgres + Redis | **326 passed, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (264 source files) |
| `npm --prefix apps/web run lint` / `typecheck` / `build` / `format:check` | pass |

Behavior notes:

- `GET /accounts` is tenant-scoped and returns masked login, broker/server, access/mode, status,
  last sync and created time, newest first. `GET /accounts/{id}` filters by both id and user, so a
  foreign account is a 404 rather than a leak.
- Detail decrypts the stored login/password only for the read, calls the injected validator, and
  returns a snapshot (balance/equity/margin/free margin/leverage/currency/trade flag/as_of). A
  broker failure marks the stored account `error` and returns the detail with `snapshot: null`; the
  UI shows a localized live-unavailable warning instead of fake numbers.
- The Mini App list shows a status dot/badge, masked login, server and last sync, with loading,
  empty and retryable error states. Detail shows the balance hero, the four margin/leverage fields
  and a refresh action; both use logical properties so fa/RTL and en/LTR are first-class.
- Disconnect/delete is intentionally T-006-09; the detail screen links to positions and refresh
  but does not pretend a delete endpoint exists yet.

## Remaining account work

- T-006-07b: supervisor-backed validation against a real Aron demo.
- T-006-08: account list/detail with live balances.
- T-006-09: deletion and credential wipe.
