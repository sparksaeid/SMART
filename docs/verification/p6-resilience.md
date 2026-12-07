# Phase 6 verification - Read-only and resilience

## T-006-14 - Monitor read-only enforcement

Status: done 2026-12-07
Files: `packages/brokers/src/smart_brokers/gateway.py`,
`tests/security/test_read_only.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/security/test_read_only.py -q` | **5 passed** |
| `uv run pytest -m "not slow"` with local Postgres + Redis | **342 passed, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (276 source files) |

Behavior notes:

- `MonitorGateway`, `Mt5MonitorGateway` and `SimulatedGateway` have none of `place_order`,
  `modify_position` or `close_position` in their public surface; the test asserts the disjoint set
  and that `getattr` raises `AttributeError`. `TradeGateway`/`SimulatedTradeGateway` do expose all
  three.
- `require_trade_access` is the runtime guard: it returns a `TradeGateway` unchanged, or raises
  typed `ReadOnlyViolation` and calls the supplied audit callback for a monitor gateway. The test
  records `read_only_violation`.
- This is enforcement by construction plus a guard, not a monitor class that silently implements
  trade methods and refuses at call time. The API audit sink will pass the callback when a
  trade-capable service is wired in P13.

## T-006-15 - Reconnect, circuit breaker and health

Status: done 2026-12-07
Files: `packages/brokers/src/smart_brokers/mt5/{health,gateway}.py`,
`tests/integration/test_broker_recovery.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/integration/test_broker_recovery.py -q` | **2 passed** |
| `uv run pytest -m "not slow"` with local Postgres + Redis | **344 passed, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (278 source files) |

Behavior notes:

- `CircuitBreaker` is closed -> open after `failure_threshold` transport failures (default 3), with
  a `reset_timeout` (default 30 s) before half-open. `ensure_closed` raises typed `Disconnected`
  while open, so a dropped terminal blocks new calls/trades instead of hammering it.
- `Mt5MonitorGateway` records failures only for `Disconnected`/`BrokerTimeout`; auth errors do not
  open the breaker. A success in half-open closes it and clears failures. `gateway.health` exposes
  state, failure count, opened-at and next-retry-at for the admin/utilization view.
- The test proves: two drops open the breaker, a third call never reaches the vendor client, the
  reset window recovers to half-open/closed, and an auth failure leaves the breaker closed. The
  terminal supervisor still owns process restart; the breaker owns call admission.
