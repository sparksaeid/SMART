# Cross-Cutting Specification: Testing and Quality

**Feature**: `cross-cutting/testing`
**Status**: Planned
**Source**: SRS 21, 23, 26; NFR-006, NFR-007
**Input**: The test pyramid, mandatory suites, coverage gates, fixtures and CI policy for a
financial product.

## Why

Backtest/live parity, money correctness, tenant isolation and risk limits cannot be verified by
manual clicking. The test suite is the evidence that the product is safe to release.

## User stories

### US-1: Trust the engine and risk logic (P1)

Engine, risk, sessions and news have unit, property, golden and look-ahead tests before features
use them.

**Independent test**: Coverage >= 90 % for those packages; property invariants hold; golden/parity
fixtures are deterministic.

### US-2: Trust the API and tenants (P1)

Every endpoint has integration tests and an IDOR attempt; migrations up/down and worker recovery are
tested against disposable services.

**Independent test**: The route-table IDOR matrix is complete; a cross-tenant request always fails.

### US-3: Trust the UI flows (P2)

Key user journeys pass Playwright at mobile sizes in fa/en, dark/light, with accessibility checks
and no real network.

**Independent test**: Onboarding -> backtest -> result, account monitor, paper, versioning and admin
smoke flows pass in CI.

### US-4: Keep the suite fast and honest (P2)

Unit tests run fast without Docker; integration/e2e are marked and run in CI; flaky tests are
quarantined with an owner, never silently retried to green.

**Independent test**: CI reports durations and coverage; a flaky test has an issue and an expiry.

## Requirements

- **NFR-006**: Engine/risk/sessions/news >= 90 % line coverage; overall >= 80 %; mandatory suites:
  unit, property, parity, integration, tenant isolation, e2e smoke.
- **NFR-007**: Ruff, mypy strict, eslint, tsc strict and prettier pass in CI; test files follow the
  same size/quality rules.
- Tests MUST NOT call a real broker, Telegram API or paid data provider; fixtures are synthetic or
  recorded with secrets removed.
- Every bug fix MUST add a regression test; every security/data-integrity fix adds a failure case.
- Property tests MUST cover equity identity, no negative volume/oversell, determinism and
  look-ahead.
- Parity tests MUST compare backtest vs. replay/paper on the same events.
- Golden tests MUST pin strategy output on a fixed dataset; updating one requires a version
  decision.
- Contract tests MUST cover `BrokerGateway`, `MarketDataProvider` and `NewsProvider`.
- The IDOR suite MUST enumerate routes and attempt foreign ids on every parameterized endpoint.
- Flaky tests MUST be quarantined with an issue, owner and expiry; no blind retries in CI.
- Tests MUST be deterministic in CI (fixed timezone/locale/seed where relevant).

## Acceptance scenarios

1. **Given** a new endpoint with a path parameter, **When** CI runs, **Then** the IDOR matrix fails
   if the endpoint is not covered.
2. **Given** a property run of 10k cases, **When** equity/volume invariants are checked, **Then** no
   violation exists.
3. **Given** the parity fixture, **When** backtest and replay run, **Then** trades/equity match.
4. **Given** a broken golden behavior, **When** the strategy changes, **Then** the golden test fails
   until the version/changelog decision is made.
5. **Given** a flaky test, **When** it is quarantined, **Then** CI records it and the release gate
   shows the exception with an expiry.
6. **Given** the full CI, **When** it completes, **Then** coverage thresholds and all mandatory
   suites pass.

## Success criteria

- Coverage thresholds met and reported per package.
- 100 % route coverage by integration/IDOR tests.
- Parity/golden/property suites are deterministic across two CI runs.
- The e2e smoke suite passes on the target mobile viewport in fa/en.
- No test requires a real external service or secret.

## Out of scope

Formal verification, mutation testing at scale, performance load tests beyond the defined budgets
(P11), fuzzing every parser (targeted fuzz only).

## Assumptions and dependencies

- P1 CI and local services exist; Docker is available in CI.
- Recorded MT5/news fixtures are sanitized and committed as small files.
- Test data generators are deterministic and seeded.
