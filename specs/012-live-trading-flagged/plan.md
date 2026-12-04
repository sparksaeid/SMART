# Implementation Plan: Live Trading (Enabled, Strictly Gated)

**Feature**: `012-live-trading-flagged`
**Status**: Planned
**Constitution**: principles II, III, IV, V, VII

## Execution architecture

```
strategy intent
   -> Risk Guard (P8) -> ExecutionService (persist intent, client_order_id)
   -> TradeGateway (MT5 terminal, trade access) -> broker
   -> confirmation -> ReconciliationService (positions/orders/deals)
   -> instance events / notifications / audit
```

- `TradeGateway` extends the P6 port with `place_order`, `modify_position`, `close_position`.
  It is constructed only when `LIVE_TRADING_ENABLED` and `access_level=trade`; monitor/paper paths
  cannot import/construct it (enforced by module boundary + tests).
- `ExecutionService` is the only writer of live orders. It persists the intent and client id in one
  transaction before calling the gateway. A retry reuses the client id; the gateway/broker must be
  idempotent or reconciliation resolves it.
- `client_order_id` = UUID v7 generated per intent; stored with instance, symbol, side and a hash
  of the decision. Duplicate detection is by client id + state, not by time.
- Unknown outcomes are `pending_reconcile`, retain risk and block new entries for that symbol until
  resolved. Never blindly resubmit.

## Reconciliation

- Every N seconds (config, default 5): fetch open orders/positions/deals, match client ids,
  update local state, release/retain risk, emit events.
- On startup and after reconnect, run a full reconciliation before accepting new intents.
- Broker-side SL/TP remain authoritative if the terminal is lost; the local state reconciles when
  it returns.
- A reconciliation mismatch raises an alert, pauses the instance and notifies the admin.

## Gates and consent

- Live eligibility = trade access + second consent (versioned) + valid risk profile + paper
  qualification (FR-062) + `LIVE_TRADING_ENABLED` + admin not in maintenance/global stop.
- The API returns `missing_items`; the UI never guesses. Consent text is versioned and stored with
  hash/language/timestamp; a bump requires re-consent.
- Hold-to-confirm for live start and emergency stop; haptic + explicit text.

## Controls

- Instance: start/pause/stop; emergency stop with `flat_all` or `stop_new_entries`; resume requires
  explicit action.
- User: emergency stop across their live instances.
- Admin: global kill-switch (all live), maintenance mode, force-pause.
- Every control is idempotent, audited and notified; a disabled flag short-circuits before any
  broker call.

## Risk and sizing

- Risk Guard runs before execution, identical to backtest/paper. Sizing modes: risk % of balance,
  fixed lots, fixed money risk; hard caps clamp; mandatory SL by default.
- Daily/weekly/drawdown limits pause the instance; a loss limit closes or stops per the profile.
- Max spread/slippage and min free margin are checked immediately before send.

## Demo soak and rollout

1. Deploy the candidate to an isolated demo terminal; enable live for a test instance owned by the
   admin.
2. Run for >= 14 days across normal, volatile and disconnect scenarios; record every trade,
   reconciliation, risk decision and incident.
3. Fix findings; rerun the fault-injection suite.
4. Owner reviews the soak report and legal/domain gates; production enablement is a separate
   decision. Tagging 1.0.0 does not enable production.

## Testing

- Contract: trade gateway against a simulated broker; idempotency and typed errors.
- Fault injection: timeout after send, disconnect, duplicate callback, crash before/after persist,
  reconciliation mismatch, restart replay.
- Property: no duplicate client id; no order without persisted intent; risk never exceeds caps.
- Integration: enable-live gates, consent, emergency/global stop, flag-off path.
- Demo soak: manual but recorded; not part of CI.

## Risks

- Duplicate orders: client id + persist-before-send + reconciliation; test every failure point.
- Broker/terminal instability: circuit breaker, safe disconnect policy, admin alerts.
- Credential exposure: trade password encrypted, tmpfile only, scrubber, no argv.
- Scope pressure: production enablement is explicitly out of the 1.0.0 tag; do not conflate.
