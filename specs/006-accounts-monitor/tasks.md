# Tasks: Accounts and Monitoring

**Feature**: `006-accounts-monitor`
**Status**: In progress
**Rule**: T-006-01 is a hard gate; no adapter code before the spike ADR is accepted.

### T-006-01 - Run the Wine/MT5 spike and record the ADR
- **Status**: done 2026-12-07
- **Goal**: Prove login/read/demo-order on the VPS; choose the bridge and measure resources.
- **Files**: `docs/adr/0006-mt5-bridge-spike.md`, `docs/verification/mt5-spike.md`.
- **Acceptance**: every call in TP-1 is demonstrated; RAM/CPU per terminal recorded; cleanup done.
- **Test**: manual spike checklist (recorded commands/logs, no secrets)
- **Requirements**: FR-010, FR-013, FR-024
- **Depends**: none

### T-006-02 - Define the BrokerGateway port and typed errors
- **Status**: done 2026-12-07
- **Goal**: Async gateway protocol, access levels and typed errors; simulated adapter.
- **Files**: `packages/brokers/src/smart_brokers/{gateway,errors,simulated}.py`.
- **Acceptance**: contract tests pass on the simulated adapter; monitor has no trade methods.
- **Test**: `tests/contract/test_broker_gateway.py`
- **Requirements**: FR-024, SEC-004
- **Depends**: T-006-01

### T-006-03 - Implement credential envelope encryption
- **Status**: done 2026-12-07
- **Goal**: AES-256-GCM per-record keys, KEK loading, masked output and rotation-ready key ids.
- **Files**: `packages/core/src/smart_core/crypto.py`, `tests/security/test_credentials.py`.
- **Acceptance**: round-trip works; ciphertext differs per record; no plaintext in DB/logs.
- **Test**: `tests/security/test_credentials.py`
- **Requirements**: FR-012, SEC-002, SEC-003
- **Depends**: T-001-01

### T-006-04 - Add account and terminal models
- **Status**: done 2026-12-07
- **Goal**: Account/credential/terminal registry tables with tenant indexes and status.
- **Files**: `apps/api/src/smart_api/models/account.py`, `migrations/versions/*_accounts.py`.
- **Acceptance**: migration up/down passes; credentials are ciphertext columns only.
- **Test**: `tests/integration/test_account_models.py`
- **Requirements**: FR-010, FR-015
- **Depends**: T-006-03

### T-006-05 - Implement the MT5 read-only adapter
- **Status**: done 2026-12-07
- **Goal**: Connect/login, account info, positions, history, specs and quotes via the chosen bridge.
- **Files**: `packages/brokers/src/smart_brokers/mt5/{client,gateway,mapping}.py`.
- **Acceptance**: recorded fixture calls map correctly; timeouts/reconnect are typed.
- **Test**: `tests/unit/brokers/test_mt5_mapping.py`
- **Requirements**: FR-013, FR-020, FR-021, TP-6
- **Depends**: T-006-01, T-006-02

### T-006-06a - Add the private Wine bridge transport
- **Status**: done 2026-12-07
- **Goal**: Implement `Mt5Client` over a per-terminal JSON-lines RPC channel so the Linux
  worker can use the in-Wine adapter without importing `MetaTrader5` locally.
- **Files**: `packages/brokers/src/smart_brokers/mt5/bridge.py`,
  `apps/worker/src/smart_worker/terminals/bridge.py`.
- **Acceptance**: account/positions/history/spec/quote round-trip against a fake bridge; timeouts
  and disconnects are typed; the password never appears in argv or logs.
- **Test**: `tests/integration/test_bridge_transport.py`
- **Requirements**: TP-5, TP-8
- **Depends**: T-006-05

### T-006-06 - Build the TerminalSupervisor and capacity guard
- **Status**: done 2026-12-07
- **Goal**: Start/stop/health/restart/idle-stop terminals and enforce `MAX_ACTIVE_TERMINALS`.
- **Files**: `apps/worker/src/smart_worker/terminals/*`.
- **Acceptance**: crash -> restart with backoff; capacity refusal is friendly; utilization exposed.
- **Test**: `tests/integration/test_terminal_supervisor.py`
- **Requirements**: FR-013, TP-2, TP-3, TP-4
- **Depends**: T-006-06a

### T-006-07 - Add the account wizard and validation API
- **Status**: done 2026-12-07
- **Goal**: Broker -> credentials -> verify wizard; validate before save; friendly errors.
- **Files**: `apps/api/src/smart_api/routers/accounts.py`, `apps/web/src/features/accounts/AddAccount/*`.
- **Acceptance**: wrong server/password/timeout messages; nothing saved on failure; rate-limited.
- **Test**: `tests/integration/test_account_create.py`, `apps/web/src/features/accounts/AddAccount.test.tsx`
- **Requirements**: FR-010, FR-011, FR-012, SEC-007
- **Depends**: T-006-04, T-006-05

### T-006-07b - Wire account validation to the terminal supervisor
- **Status**: done 2026-12-07 (wiring; real demo check pending owner credentials)
- **Goal**: Replace the unavailable validator with a one-shot supervisor-backed MT5 login: start
  the isolated terminal, connect the bridge, read the account, then stop the terminal.
- **Files**: `apps/api/src/smart_api/services/account_validation.py`,
  `apps/worker/src/smart_worker/terminals/*`, `deploy/` terminal wrapper.
- **Acceptance**: a real Aron demo login validates through the bridge; auth/timeout/disconnect map
  to the existing API codes; the terminal stops after the attempt.
- **Test**: `tests/integration/test_account_validation_wiring.py` (fake bridge) plus a recorded
  VPS demo check.
- **Requirements**: FR-011, SEC-007, TP-2, TP-5
- **Depends**: T-006-06, T-006-07

### T-006-08 - Build the account list and detail
- **Status**: done 2026-12-07
- **Goal**: Status dot, balances/equity/margin/leverage/currency, last sync, disconnect.
- **Files**: `apps/web/src/features/accounts/{List,Detail}.tsx`.
- **Acceptance**: status and balances match the API; loading/empty/error states exist.
- **Test**: `apps/web/src/features/accounts/*.test.tsx`
- **Requirements**: FR-013, FR-015
- **Depends**: T-006-07b

### T-006-09 - Add account deletion and credential wipe
- **Status**: done 2026-12-07
- **Goal**: Confirm, stop the terminal, wipe ciphertext and audit; revoke provider connection.
- **Files**: `apps/api/src/smart_api/services/accounts.py`, `apps/web/src/features/accounts/DeleteSheet.tsx`.
- **Acceptance**: terminal stops, ciphertext is gone, syncs stop, audit entry exists.
- **Test**: `tests/integration/test_account_delete.py`
- **Requirements**: FR-014, SEC-010
- **Depends**: T-006-06, T-006-08

### T-006-10 - Stream positions and equity
- **Status**: done 2026-12-07
- **Goal**: `account:{id}` WS channel with live P/L, heartbeat and reconnect.
- **Files**: `apps/api/src/smart_api/ws/account.py`, `apps/web/src/features/positions/usePositions.ts`.
- **Acceptance**: updates < 1 s locally; foreign user rejected; reconnect resumes.
- **Test**: `tests/integration/test_ws_account.py`
- **Requirements**: FR-020, NFR-002, NFR-005
- **Depends**: T-006-06

### T-006-10b - Wire the account stream to a persistent terminal
- **Status**: done 2026-12-07 (wiring; real demo check pending owner credentials)
- **Goal**: Keep one terminal/gateway per monitored account, feed `AccountStreamProvider`, restart
  on terminal loss and stop it on delete.
- **Files**: `apps/api/src/smart_api/services/account_stream.py`,
  `apps/worker/src/smart_worker/terminals/*`.
- **Acceptance**: positions/equity update in < 1 s from a demo terminal; a terminal restart resumes
  the stream; delete stops the process.
- **Test**: `tests/integration/test_account_stream_wiring.py` plus a VPS demo check.
- **Requirements**: FR-020, NFR-002, NFR-005, TP-3
- **Depends**: T-006-07b, T-006-10

### T-006-11 - Build history filters and CSV export
- **Status**: done 2026-12-07
- **Goal**: Date/symbol/side/result/source filters, infinite scroll and export.
- **Files**: `apps/api/src/smart_api/routers/history.py`, `apps/web/src/features/history/*`.
- **Acceptance**: filters match the fixture; export rows are exact and tenant-scoped.
- **Test**: `tests/integration/test_history_api.py`
- **Requirements**: FR-021, SEC-005
- **Depends**: T-006-10

### T-006-12 - Build the position detail chart
- **Status**: done 2026-12-07
- **Goal**: Mini price chart with entry/exit markers, SL/TP lines and a timeline.
- **Files**: `apps/web/src/features/positions/PositionDetail.tsx`.
- **Acceptance**: markers/prices match the trade; RTL and reduced-motion pass.
- **Test**: `apps/web/src/features/positions/PositionDetail.test.tsx`
- **Requirements**: FR-022, UX-012
- **Depends**: T-006-10b

### T-006-13 - Compute account statistics
- **Status**: done 2026-12-07
- **Goal**: P/L periods, win rate, profit factor, avg R, max DD, best/worst, calendar heatmap.
- **Files**: `packages/engine/src/smart_engine/account_stats.py`, `apps/web/src/features/stats/*`.
- **Acceptance**: a hand-computed fixture matches every stat; the heatmap reconciles with trades.
- **Test**: `tests/unit/engine/test_account_stats.py`
- **Requirements**: FR-023, UX-012
- **Depends**: T-006-11

### T-006-14 - Enforce monitor read-only at the gateway
- **Status**: done 2026-12-07
- **Goal**: Monitor gateway lacks trade methods; any call raises and audits.
- **Files**: `packages/brokers/src/smart_brokers/mt5/gateway.py`, `tests/security/test_read_only.py`.
- **Acceptance**: no monitor path can place/modify/close; the test inspects the public surface.
- **Test**: `tests/security/test_read_only.py`
- **Requirements**: FR-024, SEC-004
- **Depends**: T-006-05

### T-006-15 - Add reconnect, circuit breaker and health
- **Status**: done 2026-12-07
- **Goal**: Typed disconnect handling, backoff, health metrics and admin visibility.
- **Files**: `packages/brokers/src/smart_brokers/mt5/{client,health}.py`.
- **Acceptance**: a dropped terminal becomes Disconnected; new trades block; health recovers.
- **Test**: `tests/integration/test_broker_recovery.py`
- **Requirements**: FR-013, TP-8, NFR-005
- **Depends**: T-006-06

### T-006-16 - Finish the accounts/positions/stats E2E
- **Status**: done 2026-12-07
- **Goal**: Add account (fixture) -> positions -> history -> detail -> stats -> delete.
- **Files**: `apps/web/e2e/accounts.spec.ts`, `docs/verification/p6.md`.
- **Acceptance**: the flow passes at 360 px fa/en dark/light with the fixture gateway.
- **Test**: `apps/web/e2e/accounts.spec.ts`
- **Requirements**: FR-010, FR-020, FR-021, FR-023
- **Depends**: T-006-09, T-006-11, T-006-12, T-006-13
