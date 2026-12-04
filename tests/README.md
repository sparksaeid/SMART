# Tests

Cross-package test suites. Follow the pyramid in SRS section 23:

- `tests/unit` - pure units (engine indicators, risk, sessions, news, schema forms)
- `tests/property` - hypothesis invariants (equity, volumes, determinism, look-ahead)
- `tests/parity` - backtest vs replay-live parity
- `tests/integration` - API + disposable Postgres/Redis
- `tests/security` - tenant isolation/IDOR, log scrubbing, auth
- `tests/e2e` - Playwright smoke flows (frontend)

No test may call a real broker, real Telegram API or a paid data provider.
