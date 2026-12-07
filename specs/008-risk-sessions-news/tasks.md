# Tasks: Risk, Sessions and News

**Feature**: `008-risk-sessions-news`
**Status**: Planned
**Rule**: tests-first for limits, DST and news gates. No real calendar API in tests.

### T-008-01 - Define the risk profile schema and presets
- **Status**: done 2026-12-08
- **Goal**: Flat profile model, validation, Safe/Standard/Aggressive presets and clamping.
- **Files**: `packages/risk/src/smart_risk/{profile,presets}.py`.
- **Acceptance**: every field validates; presets merge and clamp; hard caps are explicit.
- **Test**: `tests/unit/risk/test_profile.py`
- **Requirements**: RG-1, FR-070
- **Depends**: T-002-01

### T-008-02 - Implement the Risk Guard core
- **Status**: done 2026-12-08
- **Goal**: Accept/modify/reject intents with the documented check order and effective values.
- **Files**: `packages/risk/src/smart_risk/{guard,limits}.py`.
- **Acceptance**: each limit boundary is enforced; accepted risk never exceeds caps.
- **Test**: `tests/unit/risk/test_guard.py`
- **Requirements**: RG-1, RG-2, FR-070
- **Depends**: T-008-01, T-002-05

### T-008-03 - Add risk decisions, reasons and pause/resume
- **Status**: done 2026-12-08
- **Goal**: Persist decisions, localize reasons and transition to `paused_by_risk`.
- **Files**: `packages/risk/src/smart_risk/reasons.py`, `apps/api/src/smart_api/models/risk.py`.
- **Acceptance**: every reason code has fa/en text; pause notifies; resume is explicit.
- **Test**: `tests/unit/risk/test_reasons.py`, `tests/integration/test_risk_pause.py`
- **Requirements**: RG-1, RG-2, FR-120
- **Depends**: T-008-02

### T-008-04 - Implement sessions and DST-safe gates
- **Status**: done 2026-12-08
- **Goal**: Window config, UTC conversion, midnight splitting and block/close semantics.
- **Files**: `packages/engine/src/smart_engine/sessions.py`.
- **Acceptance**: DST transition fixtures pass; presets and Friday/Sunday toggles work.
- **Test**: `tests/unit/engine/test_sessions_dst.py`
- **Requirements**: FR-100, FR-102, FR-103, NFR-010
- **Depends**: T-002-02

### T-008-05 - Build the sessions timeline UI
- **Status**: done 2026-12-08
- **Goal**: 24h timeline, current marker, overlaps, active windows and a window editor.
- **Files**: `apps/web/src/features/sessions/*`.
- **Acceptance**: timeline matches config in fa/en; editor validates; RTL passes.
- **Test**: `apps/web/src/features/sessions/*.test.tsx`
- **Requirements**: FR-101, FR-100
- **Depends**: T-008-04, T-001-07

### T-008-06 - Add the news provider and normalization
- **Status**: done 2026-12-08
- **Goal**: Keyless feed adapter with cache, schema validation, retries and UTC/currency mapping.
- **Files**: `packages/news/src/smart_news/{provider,calendar_feed,normalize}.py`.
- **Acceptance**: fixtures normalize identically; a malformed feed is rejected and health degraded.
- **Test**: `tests/unit/news/test_normalize.py`, `tests/unit/news/test_provider.py`
- **Requirements**: FR-090, FR-092
- **Depends**: T-002-01

### T-008-07 - Build the news sync job and health surface
- **Status**: done 2026-12-08
- **Goal**: Periodic sync, revisions, cache/backoff and admin-visible health.
- **Files**: `apps/worker/src/smart_worker/jobs/news_sync.py`.
- **Acceptance**: sync is idempotent; a stale feed is marked; failures retry without duplicates.
- **Test**: `tests/integration/test_news_sync.py`
- **Requirements**: FR-090, NFR-004
- **Depends**: T-008-06

### T-008-08 - Implement the NewsGate and no-data banner
- **Status**: done 2026-12-08
- **Goal**: Blocked windows per instance, open-position protection action and coverage flag.
- **Files**: `packages/news/src/smart_news/gate.py`.
- **Acceptance**: high-impact windows block entries; missing history sets `applied=false`.
- **Test**: `tests/unit/news/test_gate.py`
- **Requirements**: FR-091, FR-093
- **Depends**: T-008-07, T-008-04

### T-008-09 - Build the risk profile form
- **Status**: done 2026-12-08
- **Goal**: Flat form, presets, hard-cap explanation and effective values.
- **Files**: `apps/web/src/features/risk/*`.
- **Acceptance**: every field renders; clamped values are explained; RTL passes.
- **Test**: `apps/web/src/features/risk/*.test.tsx`
- **Requirements**: RG-1, RG-2, UX-011
- **Depends**: T-008-01, T-003-11

### T-008-10 - Build the news page
- **Status**: done 2026-12-08
- **Goal**: Day timeline, impact chips, currency filter, countdown and affects badge.
- **Files**: `apps/web/src/features/news/*`.
- **Acceptance**: upcoming events match the API; countdown is timezone-correct; RTL passes.
- **Test**: `apps/web/src/features/news/*.test.tsx`
- **Requirements**: FR-092, UX-016
- **Depends**: T-008-07

### T-008-11 - Wire risk/sessions/news into all execution modes
- **Status**: done 2026-12-08
- **Goal**: The same gates run in backtest, paper and replay; decisions are recorded.
- **Files**: `packages/engine/src/smart_engine/simulator.py`, `apps/worker/src/smart_worker/paper/runner.py`.
- **Acceptance**: a blocked intent is blocked identically in all modes; parity stays zero-diff.
- **Test**: `tests/parity/test_gates_parity.py`
- **Requirements**: FR-102, FR-093, RG-1
- **Depends**: T-008-02, T-008-04, T-008-08

### T-008-12 - Add emergency stop and the P8 evidence gate
- **Status**: done 2026-12-08
- **Goal**: Hold-to-confirm emergency stop, pause/flatten choice, audit and a recorded walkthrough.
- **Files**: `apps/api/src/smart_api/services/emergency.py`, `apps/web/src/features/instances/EmergencyStop.tsx`, `docs/verification/p8.md`.
- **Acceptance**: stop acts within one batch; confirmation is deliberate; evidence is recorded.
- **Test**: `tests/integration/test_emergency_stop.py`, `apps/web/src/features/instances/EmergencyStop.test.tsx`
- **Requirements**: RG-3, SEC-010, UX-017
- **Depends**: T-008-03, T-008-09
