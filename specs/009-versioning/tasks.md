# Tasks: Versioning and Upgrade Flow

**Feature**: `009-versioning`
**Status**: Planned
**Rule**: upgrade/rollback are atomic; every mutation is audited.

### T-009-01 - Enforce immutable published versions
- **Status**: done 2026-12-08
- **Goal**: SemVer rules, compatibility checks and DB immutability for published rows.
- **Files**: `packages/strategy_sdk/src/smart_strategy_sdk/versioning.py`, `apps/api/src/smart_api/models/strategy.py`.
- **Acceptance**: published rows reject updates; major/minor rules are enforced; hash is required.
- **Test**: `tests/unit/sdk/test_versioning.py`
- **Requirements**: FR-080, FR-081
- **Depends**: T-003-07

### T-009-02 - Add instance version history and pin checks
- **Status**: done 2026-12-08
- **Goal**: History table, pin validation and runner cache busting.
- **Files**: `apps/api/src/smart_api/models/instance.py`, `migrations/versions/*_version_history.py`.
- **Acceptance**: an instance always resolves exactly one pinned version; history is append-only.
- **Test**: `tests/integration/test_version_history.py`
- **Requirements**: FR-081, SEC-010
- **Depends**: T-009-01

### T-009-03 - Compute the update card and parameter diff
- **Status**: done 2026-12-08
- **Goal**: Latest compatible version, changelog, new/removed/changed params with fa/en labels.
- **Files**: `apps/api/src/smart_api/services/version_diff.py`.
- **Acceptance**: diff matches a fixture with renamed/added/removed fields; no update hides a
  breaking change.
- **Test**: `tests/unit/api/test_version_diff.py`
- **Requirements**: FR-082
- **Depends**: T-009-02

### T-009-04 - Add backtest-both for versions
- **Status**: done 2026-12-08
- **Goal**: Two P5 runs with identical inputs except version/params; cache-friendly.
- **Files**: `apps/api/src/smart_api/services/version_compare.py`.
- **Acceptance**: both runs share period/symbols/costs/data_version; compare returns valid deltas.
- **Test**: `tests/integration/test_version_compare.py`
- **Requirements**: FR-082, FR-058
- **Depends**: T-009-03, T-005-15

### T-009-05 - Implement the atomic upgrade
- **Status**: done 2026-12-08
- **Goal**: Lock, migrate params, validate, write history, re-pin, resume per policy.
- **Files**: `apps/api/src/smart_api/services/upgrade.py`.
- **Acceptance**: concurrent upgrades have one winner; a failed migration leaves the old pin.
- **Test**: `tests/integration/test_upgrade.py`
- **Requirements**: FR-082, FR-083
- **Depends**: T-009-04, T-007-02

### T-009-06 - Implement rollback
- **Status**: done 2026-12-08
- **Goal**: Restore the previous version/params through the same atomic path.
- **Files**: `apps/api/src/smart_api/services/upgrade.py`.
- **Acceptance**: rollback restores exactly the stored previous state; it is audited.
- **Test**: `tests/integration/test_rollback.py`
- **Requirements**: FR-083
- **Depends**: T-009-05

### T-009-07 - Add deprecation and force-stop
- **Status**: done 2026-12-08
- **Goal**: Deprecated warnings and an admin force-stop with a localized pause reason.
- **Files**: `apps/api/src/smart_api/services/deprecation.py`, `apps/api/src/smart_api/routers/admin_strategies.py`.
- **Acceptance**: deprecated instances run with a warning; force-stop pauses and notifies.
- **Test**: `tests/integration/test_deprecation.py`
- **Requirements**: FR-084, SEC-010
- **Depends**: T-009-02

### T-009-08 - Build the update/compare/upgrade UI
- **Status**: done 2026-12-08
- **Goal**: Update card, changelog/diff, backtest-both, Compare, upgrade/rollback confirmations.
- **Files**: `apps/web/src/features/versioning/*`.
- **Acceptance**: the flow works at 360 px fa/en; destructive actions confirm; warnings are clear.
- **Test**: `apps/web/src/features/versioning/*.test.tsx`, `apps/web/e2e/upgrade.spec.ts`, `tests/integration/test_version_compare_api.py`
- **Requirements**: FR-082, FR-083, UX-017
- **Depends**: T-009-05, T-009-06, T-005-14
