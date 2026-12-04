# Tasks: Live Trading (Enabled, Strictly Gated)

**Feature**: `012-live-trading-flagged`
**Status**: Planned
**Rule**: no live task ships without a fault-injection test. Flag-off must always be safe.

### T-012-01 - Add the trade gateway and capability split
- **Goal**: Trade methods only on `TradeGateway`; monitor/paper cannot construct it.
- **Files**: `packages/brokers/src/smart_brokers/{trade_gateway,access}.py`.
- **Acceptance**: static/import test proves monitor/paper have no trade methods; typed errors.
- **Test**: `tests/security/test_trade_capability.py`
- **Requirements**: SEC-004, FR-070
- **Depends**: T-006-14

### T-012-02 - Add live consent and eligibility gates
- **Goal**: Trade access + versioned second consent + risk profile + paper qualification.
- **Files**: `apps/api/src/smart_api/services/live_gates.py`, `apps/web/src/features/live/EnableLive.tsx`.
- **Acceptance**: each missing gate returns an exact reason; success stores consent and audits.
- **Test**: `tests/integration/test_live_gates.py`
- **Requirements**: FR-070, FR-062, SEC-010
- **Depends**: T-007-09, T-008-09

### T-012-03 - Persist intents and client order ids
- **Goal**: Transactional intent/order persistence before send; duplicate detection.
- **Files**: `apps/api/src/smart_api/models/live_order.py`, `apps/worker/src/smart_worker/live/execution.py`.
- **Acceptance**: no send without a persisted intent; repeated client id is not resubmitted.
- **Test**: `tests/integration/test_live_intent.py`
- **Requirements**: FR-071, NFR-005
- **Depends**: T-012-01

### T-012-04 - Implement the execution service
- **Goal**: Risk-approved intent -> trade gateway -> confirmation; typed rejected/unknown.
- **Files**: `apps/worker/src/smart_worker/live/execution.py`.
- **Acceptance**: every outcome is recorded; unknown retains risk and blocks the symbol.
- **Test**: `tests/integration/test_live_execution.py`
- **Requirements**: FR-071, FR-073
- **Depends**: T-012-03, T-008-02

### T-012-05 - Implement reconciliation
- **Goal**: Periodic/startup/reconnect reconciliation of orders/positions/deals by client id.
- **Files**: `apps/worker/src/smart_worker/live/reconcile.py`.
- **Acceptance**: a timeout-after-send resolves without a duplicate; a mismatch pauses/alerts.
- **Test**: `tests/integration/test_reconciliation.py`
- **Requirements**: FR-071, NFR-005
- **Depends**: T-012-04

### T-012-06 - Add live start/pause/stop and emergency stop
- **Goal**: Controls with hold-to-confirm, flat-all vs. stop-new-entries and audit.
- **Files**: `apps/api/src/smart_api/services/live_control.py`, `apps/web/src/features/live/Controls.tsx`.
- **Acceptance**: emergency stop acts within one batch; choices are explicit; idempotent.
- **Test**: `tests/integration/test_live_controls.py`, `apps/web/src/features/live/Controls.test.tsx`
- **Requirements**: FR-072, RG-3, UX-017
- **Depends**: T-012-04, T-008-12

### T-012-07 - Add the admin global kill-switch and maintenance mode
- **Goal**: Stop all live instances, maintenance flag, force-pause and audit.
- **Files**: `apps/api/src/smart_api/services/global_stop.py`, `apps/web/src/features/admin/LiveStop.tsx`.
- **Acceptance**: all live instances stop within one batch; flag-off blocks every live call.
- **Test**: `tests/integration/test_global_kill_switch.py`
- **Requirements**: FR-072, SEC-004
- **Depends**: T-010-05, T-012-04

### T-012-08 - Add the disconnected safe policy
- **Goal**: Terminal loss blocks new entries, keeps broker SL/TP, notifies and reconciles on return.
- **Files**: `apps/worker/src/smart_worker/live/safe_policy.py`.
- **Acceptance**: no new order after disconnect; broker SL/TP untouched; recovery reconciles.
- **Test**: `tests/integration/test_live_disconnect.py`
- **Requirements**: TP-8, NFR-005, FR-071
- **Depends**: T-006-15, T-012-05

### T-012-09 - Add trade-credential handling
- **Goal**: Trade password encrypted, decrypted only at terminal start, tmpfile 0600, no logs.
- **Files**: `packages/brokers/src/smart_brokers/mt5/credentials.py`.
- **Acceptance**: no plaintext in DB/logs/argv; temp file removed; rotation-ready.
- **Test**: `tests/security/test_trade_credentials.py`
- **Requirements**: TP-5, SEC-002, SEC-003
- **Depends**: T-006-03

### T-012-10 - Add sizing modes and live risk enforcement
- **Goal**: Risk %/fixed lots/fixed money, caps, SL required, spread/margin checks before send.
- **Files**: `packages/risk/src/smart_risk/{sizing,live_limits}.py`.
- **Acceptance**: every mode matches a hand-computed fixture; caps clamp; no SL -> reject.
- **Test**: `tests/unit/risk/test_live_sizing.py`
- **Requirements**: FR-073, RG-1
- **Depends**: T-008-02

### T-012-11 - Run the fault-injection suite
- **Goal**: Timeout, disconnect, duplicate callback, crash before/after persist, replay.
- **Files**: `tests/faults/test_live_faults.py`, `docs/verification/live-faults.md`.
- **Acceptance**: zero duplicate orders; every failure resolves to a recorded state.
- **Test**: `tests/faults/test_live_faults.py`
- **Requirements**: FR-071, NFR-005
- **Depends**: T-012-05, T-012-08, T-012-10

### T-012-12 - Run the demo soak and record the production decision
- **Goal**: >= 14 days demo live run with trades, reconciliation, incidents and recovery.
- **Files**: `docs/verification/live-demo-soak.md`.
- **Acceptance**: no unreconciled order; incidents documented; owner decision recorded; production
  remains disabled until sign-off.
- **Test**: manual soak checklist
- **Requirements**: FR-070, FR-071, FR-072, SEC-004
- **Depends**: T-012-06, T-012-07, T-012-11
