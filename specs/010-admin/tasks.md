# Tasks: Admin Panel

**Feature**: `010-admin`
**Status**: Planned
**Rule**: every admin mutation is audited; no admin response may contain a secret.

### T-010-01 - Add admin role enforcement and audit middleware
- **Status**: done 2026-12-08
- **Goal**: Server-side admin dependency, 403 tests and audit for every admin mutation.
- **Files**: `apps/api/src/smart_api/auth/admin.py`, `apps/api/src/smart_api/middleware/admin_audit.py`.
- **Acceptance**: normal users get 403 on every admin route; mutations write actor/target/diff.
- **Test**: `tests/security/test_admin_access.py`
- **Requirements**: SEC-010, SEC-005
- **Depends**: T-001-04, T-001-13

### T-010-02 - Build the health/metrics aggregation
- **Status**: done 2026-12-08
- **Goal**: Active users/instances, running runs, queue depth, error rate, terminal/feed health.
- **Files**: `apps/api/src/smart_api/services/health.py`, `apps/worker/src/smart_worker/health.py`.
- **Acceptance**: fixture metrics render with `as of` timestamps; a failing component is visible.
- **Test**: `tests/integration/test_admin_health.py`
- **Requirements**: NFR-004, ADM-1
- **Depends**: T-005-09, T-006-15

### T-010-03 - Build user search, support view and suspension
- **Status**: done 2026-12-08
- **Goal**: Search, redacted support view, suspend/unsuspend, limits/quota editing.
- **Files**: `apps/api/src/smart_api/routers/admin_users.py`, `apps/web/src/features/admin/Users/*`.
- **Acceptance**: no credential fields returned; suspension blocks API; actions audited.
- **Test**: `tests/integration/test_admin_users.py`
- **Requirements**: ADM-2, SEC-010
- **Depends**: T-010-01

### T-010-04 - Add strategy publish/deprecate/force-stop UI
- **Status**: done 2026-12-08
- **Goal**: Publish with checks, deprecate, force-stop, adoption by version and changelog editing.
- **Files**: `apps/api/src/smart_api/routers/admin_strategies.py`, `apps/web/src/features/admin/Strategies/*`.
- **Acceptance**: failing tests/golden block publish; adoption matches instances; actions audited.
- **Test**: `tests/integration/test_admin_strategies.py`
- **Requirements**: ADM-3, FR-030, SEC-010
- **Depends**: T-009-07, T-010-01

### T-010-05 - Build instance operations and global stop
- **Status**: done 2026-12-08
- **Goal**: Filter instances, force pause/stop, global emergency stop, maintenance toggle.
- **Files**: `apps/api/src/smart_api/routers/admin_instances.py`, `apps/api/src/smart_api/services/global_stop.py`.
- **Acceptance**: global stop reaches live instances within one batch; typed confirmation; audited.
- **Test**: `tests/integration/test_admin_global_stop.py`
- **Requirements**: ADM-4, SEC-010
- **Depends**: T-008-12, T-010-01

### T-010-06 - Build data coverage and quality admin
- **Status**: done 2026-12-08
- **Goal**: Coverage map, quality report, re-sync trigger and CSV import.
- **Files**: `apps/api/src/smart_api/routers/admin_data.py`, `apps/web/src/features/admin/Data/*`.
- **Acceptance**: coverage/quality match manifests; re-sync/import is audited and idempotent.
- **Test**: `tests/integration/test_admin_data.py`
- **Requirements**: ADM-5, FR-051
- **Depends**: T-004-10, T-010-01

### T-010-07 - Build news health and manual import
- **Status**: done 2026-12-08
- **Goal**: Provider health, last sync, retry and CSV import.
- **Files**: `apps/api/src/smart_api/routers/admin_news.py`, `apps/web/src/features/admin/News/*`.
- **Acceptance**: stale feed is visible; import/retry is audited; no duplicate events.
- **Test**: `tests/integration/test_admin_news.py`
- **Requirements**: ADM-6, FR-090
- **Depends**: T-008-07, T-010-01

### T-010-08 - Add log/audit search
- **Status**: done 2026-12-08
- **Goal**: Filter structured logs by user/instance/request id and view append-only audit.
- **Files**: `apps/api/src/smart_api/routers/admin_logs.py`, `apps/web/src/features/admin/Logs/*`.
- **Acceptance**: no secret appears; pagination works; audit cannot be edited.
- **Test**: `tests/security/test_admin_logs.py`
- **Requirements**: ADM-7, SEC-003, SEC-010
- **Depends**: T-001-13, T-010-01

### T-010-09 - Add flags, platform limits and broadcast
- **Status**: done 2026-12-08
- **Goal**: Edit live flag/risk ceilings/quotas; broadcast preview/target/send with delivery counts.
- **Files**: `apps/api/src/smart_api/routers/admin_flags.py`, `apps/api/src/smart_api/services/broadcast.py`.
- **Acceptance**: flag changes clamp in the Risk Guard; broadcast preview matches delivery; audited.
- **Test**: `tests/integration/test_admin_flags.py`, `tests/integration/test_broadcast.py`
- **Requirements**: ADM-8, ADM-9, FR-057, SEC-010
- **Depends**: T-008-02, T-010-01

### T-010-10 - Build the admin UI and E2E
- **Status**: done 2026-12-08
- **Goal**: Desktop shell, dashboard, tables, confirmations and the admin E2E flow.
- **Files**: `apps/web/src/features/admin/*`, `apps/web/e2e/admin.spec.ts`.
- **Acceptance**: all ADM screens render loading/empty/error; 403/confirmations work; E2E passes.
- **Test**: `apps/web/e2e/admin.spec.ts`
- **Requirements**: ADM-1, ADM-2, ADM-3, ADM-4, UX-019
- **Depends**: T-010-02, T-010-03, T-010-04, T-010-05
