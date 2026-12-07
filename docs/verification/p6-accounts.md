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

## Remaining account work

- T-006-07b: supervisor-backed validation against a real Aron demo.
- T-006-08: account list/detail with live balances.
- T-006-09: deletion and credential wipe.
