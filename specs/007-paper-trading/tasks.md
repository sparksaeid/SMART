# Tasks: Paper Trading

**Feature**: `007-paper-trading`
**Status**: Planned
**Rule**: no paper task may construct a broker trade gateway. Tests use fixture quotes.

### T-007-01 - Add paper instance state and migration
- **Status**: done 2026-12-07
- **Goal**: Mode, virtual balance, paper start, state blob and event/equity tables.
- **Files**: `apps/api/src/smart_api/models/instance.py`, `migrations/versions/*_paper.py`.
- **Acceptance**: migration up/down passes; state is tenant/instance scoped.
- **Test**: `tests/integration/test_paper_models.py`
- **Requirements**: FR-060, FR-061
- **Depends**: T-003-07

### T-007-02 - Implement the paper runner lifecycle
- **Status**: done 2026-12-07
- **Goal**: Start/pause/stop transitions with validation and audit.
- **Files**: `apps/worker/src/smart_worker/paper/lifecycle.py`.
- **Acceptance**: illegal transitions fail; stop flattens the simulated book; audit exists.
- **Test**: `tests/unit/paper/test_lifecycle.py`
- **Requirements**: FR-060, FR-072
- **Depends**: T-007-01

### T-007-03 - Consume live quotes with a simulated clock
- **Status**: done 2026-12-07
- **Goal**: Quote stream -> LiveClock -> strategy -> simulated execution; no broker orders.
- **Files**: `apps/worker/src/smart_worker/paper/runner.py`.
- **Acceptance**: fixture quotes produce expected trades; the trade gateway is never constructed.
- **Test**: `tests/integration/test_paper_runner.py`
- **Requirements**: FR-060, SEC-004
- **Depends**: T-007-02, T-002-10

### T-007-04 - Checkpoint and resume instance state
- **Status**: done 2026-12-07
- **Goal**: Durable state after each batch, lease-based single runner and crash resume.
- **Files**: `apps/worker/src/smart_worker/paper/state.py`.
- **Acceptance**: three kill/restart cycles produce zero duplicate trades.
- **Test**: `tests/integration/test_paper_resume.py`
- **Requirements**: NFR-005, FR-060
- **Depends**: T-007-03

### T-007-05 - Reuse trade/equity storage with source=paper
- **Status**: done 2026-12-07
- **Goal**: Paper positions/trades/equity in the shared model with correct source labels.
- **Files**: `apps/worker/src/smart_worker/paper/recorder.py`.
- **Acceptance**: P/L reconciles with the simulated account; source is always `paper`.
- **Test**: `tests/integration/test_paper_recording.py`
- **Requirements**: FR-061
- **Depends**: T-007-03

### T-007-06 - Add paper control and events API
- **Status**: done 2026-12-07
- **Goal**: Start/pause/stop, instance detail and human-readable event log.
- **Files**: `apps/api/src/smart_api/routers/instances.py`, `apps/api/src/smart_api/services/paper.py`.
- **Acceptance**: another user gets 404; events localize at read time; transitions are idempotent.
- **Test**: `tests/integration/test_paper_api.py`
- **Requirements**: FR-061, FR-072, SEC-005
- **Depends**: T-007-04, T-007-05

### T-007-07 - Stream paper instance updates
- **Status**: done 2026-12-07
- **Goal**: `instance:{id}` WS channel for status, positions, equity and decisions.
- **Files**: `apps/api/src/smart_api/ws/instance.py`.
- **Acceptance**: updates < 1 s; reconnect resumes; foreign user rejected.
- **Test**: `tests/integration/test_ws_instance.py`
- **Requirements**: FR-061, NFR-002
- **Depends**: T-007-06

### T-007-08 - Build the paper instance UI
- **Status**: done 2026-12-07
- **Goal**: PAPER badge, equity, positions, decisions log and start/pause/stop controls.
- **Files**: `apps/web/src/features/instances/{PaperDetail,Controls,Decisions}.tsx`.
- **Acceptance**: badge/status are unambiguous; controls require confirmation; RTL passes.
- **Test**: `apps/web/src/features/instances/*.test.tsx`
- **Requirements**: FR-061, FR-072, UX-017
- **Depends**: T-007-07, T-001-07

### T-007-09 - Implement the live eligibility gate
- **Status**: done 2026-12-07
- **Goal**: Running paper days, checklist and risk profile -> eligible/remaining/missing items.
- **Files**: `apps/api/src/smart_api/services/live_eligibility.py`, `apps/web/src/features/instances/LiveGate.tsx`.
- **Acceptance**: fresh instance is refused with exact missing items; after the gate it is eligible
  but not automatically live.
- **Test**: `tests/unit/api/test_live_eligibility.py`, `apps/web/src/features/instances/LiveGate.test.tsx`
- **Requirements**: FR-062, SEC-004
- **Depends**: T-007-06, T-008-09

### T-007-10 - Add paper notifications and the parity E2E
- **Status**: done 2026-12-07
- **Goal**: Position/instance notifications plus the paper replay parity and E2E flow.
- **Files**: `apps/bot/src/smart_bot/notifications.py`, `apps/web/e2e/paper.spec.ts`.
- **Acceptance**: notifications respect preferences; parity has zero diffs; the E2E passes.
- **Test**: `apps/web/e2e/paper.spec.ts`, `tests/parity/test_paper_parity.py`
- **Requirements**: FR-120, FR-121, FR-060
- **Depends**: T-007-08
