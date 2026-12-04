# Feature Specification: Hardening and Release 1.0.0

**Feature**: `011-hardening-release`
**Phase**: P11-P12
**Status**: Planned
**Source**: SRS 21, 23, 26; NFR-001, NFR-002, NFR-006, NFR-008, NFR-011, SEC-003, SEC-009, SEC-011, SEC-012, UX-013, UX-014, UX-020
**Input**: Security review, load/performance evidence, backup/restore, docs/runbooks, accessibility
and UX polish, then the release gate and `v1.0.0` tag.

## Why

A feature-complete product is not a release. This phase proves it is safe, recoverable, observable,
documented and usable under real conditions before any deployment.

## User stories

### US-1: Trust the security posture (P1)

An independent review covers auth, tenant isolation, credentials, logs, rate limits, CSP/CORS,
dependencies and admin actions; findings are fixed or explicitly accepted.

**Independent test**: The security checklist has evidence per item; secret scans and dependency
audits are clean; IDOR/scrub suites pass.

### US-2: Survive load and failure (P1)

The API, queue, WebSocket and database meet the SRS budgets; a worker crash, Redis restart or
terminal loss recovers without data loss or duplicate trades.

**Independent test**: A load script reaches the target p95/WS latency; recovery drills show correct
state and no duplicates.

### US-3: Recover from backups (P1)

Nightly `pg_dump` + candle snapshot are configured; a restore drill rebuilds a disposable copy and
verifies health and a sample backtest.

**Independent test**: The restore runbook is executed end-to-end and the results are recorded.

### US-4: Ship v1.0.0 (P1)

Docs, runbooks, accessibility, fa/en copy and the final UX polish are complete; all phase gates are
green; the release is tagged and deployment is a separate, owner-authorized step.

**Independent test**: The release checklist is complete with links to evidence; `v1.0.0` points to
the verified commit; no deployment happened without approval.

## Requirements

- **NFR-001**: Availability target 99.5 % with documented recovery steps.
- **NFR-002**: Non-job API p95 < 300 ms; WebSocket updates < 1 s from source.
- **NFR-006**: Coverage targets and mandatory suites (unit, property, parity, integration, tenant
  isolation, e2e) pass.
- **NFR-008**: README, architecture, ADRs, runbooks (deploy/rollback/key rotation/restore/incident),
  API docs, strategy guide, design doc, FAQ (fa/en) exist.
- **NFR-011**: One-command Compose deploy, automated migrations, one-command rollback.
- **SEC-003**: No secret in logs/errors/Sentry; scrubber tests pass.
- **SEC-009**: pip-audit/npm audit clean or accepted with a documented risk; pinned lockfiles.
- **SEC-011**: Export/delete flows exercised; deletion purges credentials and provider connections.
- **SEC-012**: Disclaimers and regional/live disable are verified; legal review recorded (Q9).
- **UX-013**: WCAG AA contrast, 44 px targets, keyboard/focus, screen-reader labels verified.
- **UX-014**: Performance budgets met (FCR < 1.5 s on 4G, initial JS < 250 KB gzip).
- **UX-020**: `/design` and key screens reviewed in dark/light x fa/en with screenshots stored.

## Acceptance scenarios

1. **Given** the security checklist, **When** the review is complete, **Then** every item has
   evidence or a signed accepted risk, and no critical/high finding is open.
2. **Given** the load profile, **When** it runs, **Then** p95/WS budgets pass and error rate stays
   under the agreed threshold.
3. **Given** a nightly backup, **When** restored to a disposable database, **Then** migrations,
   health checks and a sample backtest pass.
4. **Given** all phase gates, **When** the release checklist is signed, **Then** the commit is
   tagged `v1.0.0` and no deployment has occurred.
5. **Given** the accessibility audit, **When** key flows are tested with keyboard/screen reader,
   **Then** all critical issues are fixed or documented.

## Success criteria

- Zero open critical/high security findings; no secret detected in repo/history.
- Load and WS budgets met on the target single-VPS profile (or documented limits).
- Restore drill completed within the target RTO with verified data.
- All NFR-006 suites green and coverage thresholds met.
- Release checklist complete; `v1.0.0` tagged; deployment remains a separate owner-authorized step.

## Out of scope

Deployment itself (P12 execution after the tag, owner-authorized), live trading acceptance (P13),
new features. Hardening may not silently change product contracts; changes need a spec update.

## Assumptions and dependencies

- All P1-P10 features are accepted or explicitly deferred with owner approval.
- Sentry/Grafana remain optional (Q17); structured logs and `/metrics` are the baseline.
- The owner provides legal/domain decisions (Q7/Q9) before any production deployment.
