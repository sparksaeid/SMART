# Feature Specification: Live Trading (Enabled, Strictly Gated)

**Feature**: `012-live-trading-flagged`
**Phase**: P13
**Status**: Planned
**Source**: SRS 8.8, 8.12, 11.3, 13; FR-070..FR-073, D13, SEC-004
**Input**: A gated live-trading path: trade credentials, second consent, Risk Guard, idempotent
execution, reconciliation, emergency controls, admin kill-switch and a demo soak before production.

## Why

Live trading is the highest-risk capability. It is enabled in 1.0.0 by owner decision, but only
through every gate: account trade access, explicit consent, risk limits, a tested execution path
and an operator kill-switch.

## User stories

### US-1: Enable live deliberately (P1)

A user with a paper-qualified instance adds trade-access credentials, accepts a second risk
consent, sets a risk profile and enables live through a hold-to-confirm flow.

**Independent test**: Missing trade access/consent/risk profile/paper days blocks live with an exact
reason; enabling is audited and notified.

### US-2: Execute safely (P1)

A strategy intent goes intent -> Risk Guard -> execution service -> BrokerGateway -> confirmation
-> reconciliation. Orders are idempotent, persisted before send and never blindly resubmitted.

**Independent test**: A dropped connection after send leaves an unknown order; reconciliation
resolves it without a duplicate; a rejected order is recorded with a reason.

### US-3: Stay in control (P1)

The user can pause/stop an instance, choose flat-all vs. stop-new-entries for an emergency, and the
admin can globally stop all live instances and enable maintenance mode.

**Independent test**: Emergency stop acts within one event batch; global stop reaches all live
instances; both are audited and notified.

### US-4: Prove it on demo first (P1)

Before production enablement, live runs on a demo account for at least two weeks with the full
order/reconciliation/risk path; results are recorded. Production enablement is a separate owner
decision.

**Independent test**: The demo soak report shows trades, reconciliation, risk decisions, incidents
and recovery; production remains disabled until the owner signs off.

## Requirements

- **FR-070**: Live requires account `access_level=trade`, explicit second consent and a valid risk
  profile; the UI/API show exactly what is missing.
- **FR-071**: Order flow MUST be intent -> Risk Guard -> execution -> BrokerGateway -> confirmation
  -> reconciliation; orders MUST be idempotent (client order id) and reconciled every N seconds.
- **FR-072**: Per-instance start/pause/stop, a per-user emergency stop (flat all or stop new
  entries) and a global admin kill-switch MUST exist.
- **FR-073**: Position sizing MUST support risk % (default), fixed lots and fixed money risk from
  the risk profile.
- **FR-062**: Paper qualification (`MIN_PAPER_DAYS` + checklist) MUST be enforced before live.
- **SEC-004**: Trade methods exist only on a trade gateway; monitor/paper paths cannot construct
  one; `LIVE_TRADING_ENABLED=false` makes every live path unreachable.
- **RG-3**: An always-reachable emergency stop with haptic/confirmation MUST exist.
- **TP-4..TP-8**: Capacity, credential handling, read-only/trade separation, timeouts/retries/
  circuit breakers and the safe disconnected policy apply to live terminals.
- **NFR-005**: Persist intent before send; unknown results retain risk; restart/reconciliation MUST
  not duplicate orders; graceful shutdown is required.

## Acceptance scenarios

1. **Given** an investor-only account, **When** the user tries to enable live, **Then** the API
   refuses with `trade_access_required` and the UI explains how to add trade credentials.
2. **Given** all gates satisfied, **When** the user hold-confirms live, **Then** the instance is
   `live`, the consent is stored and the event is audited/notified.
3. **Given** a signal, **When** Risk Guard accepts, **Then** the order is persisted with a client
   id before send; a duplicate client id is not submitted twice.
4. **Given** a timeout after send, **When** reconciliation runs, **Then** the order is resolved as
   filled/rejected/unknown and no second order is created.
5. **Given** a disconnect, **When** the terminal is lost, **Then** no new entries are sent, SL/TP
   stay on the broker and the user is notified.
6. **Given** an emergency stop, **When** confirmed, **Then** the chosen policy executes within one
   batch and is audited.
7. **Given** `LIVE_TRADING_ENABLED=false`, **When** any live endpoint/runner is invoked, **Then**
   it is rejected with a typed error and no broker call is made.

## Success criteria

- Zero duplicate orders in fault-injection tests (timeout, disconnect, crash, replay).
- 100 % of live orders have a client id, a persisted intent and a reconciliation result.
- Emergency/global stop completes within one event batch and is idempotent.
- Demo soak >= 14 days with no unreconciled order and a recorded incident log.
- Production remains disabled until the owner signs the demo soak and legal/domain gates (Q9/Q7).

## Out of scope

Manual close/edit UI (Q10) beyond emergency flat, copy trading, multiple live brokers, MetaApi.
Production enablement is not part of tagging 1.0.0; it is a separate owner decision.

## Assumptions and dependencies

- P6 trade-access gateway and P8 Risk Guard are accepted; P7 paper qualification is enforced.
- Aron allows automated trading on a VPS (Q2) and the owner accepts the broker risk.
- Demo credentials are provided securely (Q13); no secret is committed or logged.
- The demo soak uses an isolated terminal and does not touch `signal-trader`.
