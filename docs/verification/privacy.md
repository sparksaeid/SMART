# Privacy Flows - Export and Deletion

**Date**: 2026-12-08
**Scope**: `POST /api/v1/me/export` (JSON/CSV) and `DELETE /api/v1/me`.
**Result**: tenant-scoped export is complete for user data; deletion purges private rows and stops
every MT5 terminal while keeping the append-only audit trail.

## Evidence

| Check | Result |
|-------|--------|
| `uv run pytest tests/integration/test_privacy_flows.py -q` | **1 passed** |
| `uv run pytest tests/integration/test_settings_api.py -q` | **1 passed** |
| `uv run pytest -m "not slow"` | full suite green after the change |

## Export

- JSON includes `user`, `consents`, `notifications`, `settings`, masked `accounts`, `instances`
  (strategy key/version, symbols, timeframe, mode/status, params), `backtests` (status, timestamps,
  summary) and persisted `limits`.
- CSV includes `user.csv`, `consents.csv`, `notifications.csv`, `settings.csv`, `accounts.csv`,
  `instances.csv`, `backtests.csv`, `limits.csv`.
- Only the owning user's rows are returned; a second user's account is absent. Broker credentials are
  never selected: the export contains `login_masked` only and the test asserts ciphertext/password
  markers are absent.
- The export itself is audited as `account.exported`.

## Deletion

- The request requires the typed phrase `DELETE` and is audited as `account.deleted` with counts.
- `delete_account` calls the configured `AccountTerminator.stop` for every broker account, then
  deletes broker accounts (cascading credentials and terminals), backtests, strategy instances
  (cascading paper events, trades, equity, risk decisions and version history), notifications,
  consents, settings and per-user limits in one commit.
- The user row is soft-deleted (`status=deleted`, username cleared) so a stolen Telegram session
  cannot recreate the account silently; API access returns 403 on the next call.
- The append-only audit row remains with the actor id. The test verifies another user's account is
  untouched and that credential/terminal/instance/backtest counts are zero for the deleted user.
