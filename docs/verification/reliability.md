# Reliability Drills

**Date**: 2026-12-08
**Script**: `scripts/drills/reliability.py`
**Result**: every drill recovered with correct state; no duplicate runs or trades.

## Executed evidence

```text
migration: upgrade -> downgrade -1 -> upgrade head on a disposable database
redis: dead Redis fails fast; maintenance state fails open
suites: 5 reliability suites passed (pytest exit 0)
```

Targeted suites:

- `tests/integration/test_broker_recovery.py` - transport circuit opens, blocks, half-opens and
  closes; monitor gateways stay read-only.
- `tests/integration/test_backtest_cancel.py` - idempotent submit, cancel flag, retry resets a
  failed run once, canceled runs never become done.
- `tests/integration/test_paper_runner.py` - durable checkpoint replay, lease expiry takeover and
  three restarts without duplicate trades.
- `tests/integration/test_data_sync.py` - sync lock, quality flags and manifest/health writes.
- `tests/integration/test_migrations.py` - full upgrade and downgrade to base.

## Drill notes

- **Migration rollback**: a disposable `smart_drill` database is created, upgraded to head,
  downgraded one revision and upgraded again, then dropped. The drill also exposed that the
  migration test left the shared database at base; it now upgrades back to head in a `finally`
  block.
- **Redis drop**: a client pointed at `127.0.0.1:6399` fails fast; `read_maintenance` returns
  disabled (fail-open) and the API keeps serving with rate limiting gracefully disabled, matching
  the accepted security-review risk.
- **Worker crash**: the backtest and paper suites prove queued work is claimed exactly once, failed
  runs can be retried once, and checkpoint/lease recovery produces no duplicate trades.
- **Terminal loss**: the broker recovery suite proves typed timeouts/disconnects, circuit breaking
  and recovery without placing orders from a monitor gateway.
- **Graceful shutdown**: worker `shutdown` closes the repository and Redis client; tests exercise
  the same lifecycle through the app/worker fixtures without leaked connections or duplicate
  finalization.
