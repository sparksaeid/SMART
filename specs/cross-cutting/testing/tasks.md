# Tasks: Testing and Quality

**Feature**: `cross-cutting/testing`
**Status**: Planned
**Rule**: no real external services in tests; flaky tests are quarantined, not retried.

### T-TEST-01 - Set up pytest, coverage and markers
- **Goal**: Test layout, async mode, markers, coverage thresholds and CI commands.
- **Files**: `pyproject.toml`, `tests/conftest.py`, `.github/workflows/ci.yml`.
- **Acceptance**: unit tests run without Docker; coverage reports per package; markers work.
- **Test**: `pytest --collect-only`, coverage report
- **Requirements**: NFR-006, NFR-007
- **Depends**: T-001-01

### T-TEST-02 - Add engine/risk property suites
- **Goal**: Hypothesis invariants for equity, volume, determinism and hard caps.
- **Files**: `tests/property/test_engine_invariants.py`, `tests/property/test_risk_invariants.py`.
- **Acceptance**: 10k cases pass in the deep profile; a violation shows a minimal seed.
- **Test**: `pytest -m "property or slow"`
- **Requirements**: NFR-006
- **Depends**: T-002-11, T-008-02

### T-TEST-03 - Add golden and parity gates
- **Goal**: Strategy/backtest golden fixtures and backtest/replay parity.
- **Files**: `tests/golden/*`, `tests/parity/*`.
- **Acceptance**: deterministic across two runs; a changed behavior fails until versioned.
- **Test**: `pytest tests/golden tests/parity`
- **Requirements**: NFR-006
- **Depends**: T-003-08, T-002-11

### T-TEST-04 - Add provider/gateway contract suites
- **Goal**: Contract tests for broker/marketdata/news interfaces with fake/recorded adapters.
- **Files**: `tests/contract/*`.
- **Acceptance**: every adapter passes the same contract; a monitor adapter lacks trade methods.
- **Test**: `pytest tests/contract`
- **Requirements**: NFR-006
- **Depends**: T-006-02, T-004-02, T-008-06

### T-TEST-05 - Enforce the route-table IDOR matrix
- **Goal**: Enumerate API routes and test a foreign id on every parameterized endpoint.
- **Files**: `tests/security/test_idor.py`.
- **Acceptance**: an uncovered new route fails CI; all responses are 404/403 without leakage.
- **Test**: `pytest tests/security/test_idor.py`
- **Requirements**: NFR-006, SEC-005
- **Depends**: T-SEC-04

### T-TEST-06 - Add the integration environment
- **Goal**: Postgres/Redis services, migrations, disposable schema and stable fixtures.
- **Files**: `tests/integration/conftest.py`, `compose.yaml`.
- **Acceptance**: integration tests run from a clean DB; no shared state; teardown is complete.
- **Test**: `pytest -m integration`
- **Requirements**: NFR-006, NFR-011
- **Depends**: T-001-02

### T-TEST-07 - Add the e2e smoke suite
- **Goal**: Playwright flows for onboarding, backtest, accounts, paper, versioning and admin.
- **Files**: `apps/web/e2e/*.spec.ts`, `playwright.config.ts`.
- **Acceptance**: flows pass at 360 px fa/en; no sleeps; seeded backend fixture.
- **Test**: `npm --prefix apps/web run test:e2e`
- **Requirements**: NFR-006
- **Depends**: T-005-15, T-006-16, T-007-10, T-009-08

### T-TEST-08 - Add coverage thresholds and ratchet
- **Goal**: Per-package thresholds (engine/risk >= 90 %, overall >= 80 %) and a no-regression rule.
- **Files**: `pyproject.toml`, `scripts/coverage_gate.py`.
- **Acceptance**: a drop below threshold fails CI; the report lists per-package numbers.
- **Test**: `pytest --cov` + gate script
- **Requirements**: NFR-006
- **Depends**: T-TEST-01

### T-TEST-09 - Add the flaky-test quarantine process
- **Goal**: Quarantine marker, issue/owner/expiry and release-gate visibility.
- **Files**: `tests/quarantine.json`, `scripts/check_quarantine.py`.
- **Acceptance**: an expired quarantine fails CI; a quarantined test is reported, not hidden.
- **Test**: `scripts/check_quarantine.py`
- **Requirements**: NFR-006, NFR-007
- **Depends**: T-TEST-01

### T-TEST-10 - Add the full quality gate and nightly deep run
- **Goal**: One command/job for all gates plus a nightly deep property/audit run.
- **Files**: `.github/workflows/ci.yml`, `.github/workflows/nightly.yml`, `scripts/quality.sh`.
- **Acceptance**: the release candidate passes the full gate; nightly reports are retained.
- **Test**: CI run + nightly artifact
- **Requirements**: NFR-006, NFR-007
- **Depends**: T-TEST-02, T-TEST-03, T-TEST-04, T-TEST-05, T-TEST-06, T-TEST-07, T-TEST-08, T-TEST-09
