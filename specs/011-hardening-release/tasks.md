# Tasks: Hardening and Release 1.0.0

**Feature**: `011-hardening-release`
**Status**: Planned
**Rule**: evidence or it did not happen. No deployment before the tag and owner approval.

### T-011-01 - Run the security review and fix findings
- **Status**: done 2026-12-08
- **Goal**: Auth, tenant, credential, log, rate-limit, header, dependency and admin review.
- **Files**: `docs/verification/security-review.md`, code fixes as found.
- **Acceptance**: zero open critical/high; every item has evidence or an accepted risk.
- **Test**: `tests/security/*`, audit commands recorded
- **Requirements**: SEC-003, SEC-009, SEC-001, SEC-005
- **Depends**: T-010-01

### T-011-02 - Prove export and delete flows
- **Status**: done 2026-12-08
- **Goal**: End-to-end data export and deletion including credentials/provider revocation.
- **Files**: `docs/verification/privacy.md`, `tests/integration/test_privacy_flows.py`.
- **Acceptance**: export is complete and tenant-scoped; deletion purges credentials and stops
  terminals; audit remains.
- **Test**: `tests/integration/test_privacy_flows.py`
- **Requirements**: SEC-011, FR-014
- **Depends**: T-006-09, T-001-12

### T-011-03 - Run reliability drills
- **Status**: done 2026-12-08
- **Goal**: Worker crash, Redis drop, terminal loss, graceful shutdown and migration rollback.
- **Files**: `docs/verification/reliability.md`, drill scripts under `scripts/drills/`.
- **Acceptance**: each drill recovers with correct state and no duplicates; results recorded.
- **Test**: drill scripts + `tests/integration/test_recovery.py`
- **Requirements**: NFR-005, NFR-001
- **Depends**: T-007-04, T-006-15, T-005-08

### T-011-04 - Run load and WebSocket tests
- **Status**: done 2026-12-08
- **Goal**: Measure API p95, WS latency, queue depth and error rate on a VPS-like profile.
- **Files**: `scripts/load/*`, `docs/verification/performance.md`.
- **Acceptance**: budgets met or limits documented; no error-rate spike under the target load.
- **Test**: load script report
- **Requirements**: NFR-002, NFR-003, UX-014
- **Depends**: T-005-09, T-006-10

### T-011-05 - Measure the frontend bundle and FCR
- **Status**: done 2026-12-08
- **Goal**: Bundle analyzer, route splitting, lazy charts and a throttled 4G FCR measurement.
- **Files**: `apps/web/vite.config.ts`, `docs/verification/frontend-performance.md`.
- **Acceptance**: initial JS < 250 KB gzip; FCR < 1.5 s on the profile; report stored.
- **Test**: `npm run build`, Lighthouse/Playwright trace
- **Requirements**: UX-014
- **Depends**: T-005-14, T-003-12

### T-011-06 - Set up backups and run a restore drill
- **Status**: done 2026-12-08
- **Goal**: Nightly pg_dump + candle snapshot, off-server target, restore into a disposable DB.
- **Files**: `deploy/backup/*`, `docs/runbooks/backup-restore.md`.
- **Acceptance**: restore completes within RTO; health and a sample backtest pass; recorded.
- **Test**: restore drill script
- **Requirements**: NFR-001, NFR-008
- **Depends**: T-005-07, T-004-08

### T-011-07 - Complete accessibility and RTL audits
- **Status**: done 2026-12-08
- **Goal**: WCAG AA, touch targets, keyboard/focus, screen reader, reduced motion, fa/en.
- **Files**: `docs/verification/accessibility.md`, fixes across `apps/web`.
- **Acceptance**: critical issues fixed; the report lists every check and evidence.
- **Test**: axe/Playwright + manual screen-reader checklist
- **Requirements**: UX-013, UX-020
- **Depends**: T-005-14, T-006-16, T-007-08, T-008-10

### T-011-08 - Finish the design and copy review
- **Status**: done 2026-12-08
- **Goal**: `/design` and key screens reviewed in dark/light x fa/en; copy native-quality.
- **Files**: `docs/design/screenshots/*`, `docs/verification/design-review.md`.
- **Acceptance**: anti-slop checklist passes; screenshots stored; no hard-coded/missing keys.
- **Test**: visual snapshots + i18n key check
- **Requirements**: UX-020, NFR-009, UX-001
- **Depends**: T-011-07

### T-011-09 - Write the missing docs and runbooks
- **Status**: done 2026-12-09
- **Goal**: README, architecture, ADRs, API, strategy guide, design doc, FAQ and runbooks.
- **Files**: `docs/`, `README.md`, `docs/runbooks/*`.
- **Acceptance**: every runbook command was executed; links resolve; no secrets.
- **Test**: link check + docs review
- **Requirements**: NFR-008
- **Depends**: T-011-06

### T-011-10 - Run the full release qualification
- **Status**: done 2026-12-09
- **Goal**: Full CI + coverage + audits + e2e + restore + performance on the candidate.
- **Files**: `docs/verification/release-1.0.0.md`.
- **Acceptance**: all mandatory suites pass; coverage thresholds met; evidence linked.
- **Test**: full CI + manual checklist
- **Requirements**: NFR-006, NFR-011
- **Depends**: T-011-01, T-011-02, T-011-03, T-011-04, T-011-05, T-011-06, T-011-07, T-011-08

### T-011-11 - Prepare the staging soak
- **Status**: done 2026-12-11
- **Evidence**: clean 24 h window `2026-12-10T08:59:33Z` -> `2026-12-11T08:59:33Z`; 109 samples,
  0 bad samples, 0 paper/API errors, 0 bridge/worker restarts; provider reconnect fix `ff38fad`.
  First window invalidated by a host maintenance restart. See `docs/verification/staging-soak.md`.
- **Goal**: Deploy the candidate to an isolated staging environment and soak it.
- **Files**: `deploy/staging/*`, `docs/verification/staging-soak.md`.
- **Acceptance**: health, auth, backtest, paper, monitor, news and admin flows pass for the soak
  period; no critical error.
- **Test**: staging smoke + soak report
- **Requirements**: NFR-001, NFR-011
- **Depends**: T-011-10

### T-011-12 - Tag v1.0.0 with the release checklist
- **Status**: done 2026-12-11
- **Evidence**: `CHANGELOG.md` 1.0.0, `docs/releases/1.0.0.md`, owner waiver/tag approval and the
  annotated `v1.0.0` tag on the release commit. Deployment remains `not_deployed`.
- **Goal**: Changelog, version, checklist, tag and a separate owner-approved deployment plan.
- **Files**: `CHANGELOG.md`, `docs/releases/1.0.0.md`, git tag.
- **Acceptance**: `v1.0.0` points to the verified commit; deployment has not happened; rollback is
  documented.
- **Test**: `git tag --verify`, release checklist
- **Requirements**: NFR-008, NFR-011
- **Depends**: T-011-11
