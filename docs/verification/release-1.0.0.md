# Release 1.0.0 Qualification

**Date**: 2026-12-09
**Candidate**: the commit containing this report (CI run linked from the PR)
**Verdict**: automated gates **PASS**; release claim **BLOCKED** by Q24/Q25 until the owner decides
whether 1.0.0 ships with live disabled or Q24/Q25 close first.

## Mandatory suites

| Gate | Result | Evidence |
|------|--------|----------|
| Backend lint/format/types | pass | `uv run ruff check .`, `ruff format --check .`, `mypy .` |
| Backend tests | **513 passed, 2 skipped** | `uv run pytest` |
| Coverage | **85% total** | `docs/verification/coverage.json` |
| Engine / sessions / risk / news | **96.3% / 100% / 93.0% / 94.6%** | coverage JSON + focused sessions run |
| Frontend lint/format/types | pass | `npm --prefix apps/web run lint/format:check/typecheck` |
| Frontend unit | **138 passed** | `npm --prefix apps/web run test` |
| E2E | **43 passed** | `npm --prefix apps/web run e2e` |
| Build | pass | `npm --prefix apps/web run build`, initial JS 169.23 KB gzip |
| i18n | **1,196 keys** | `python scripts/check_i18n_keys.py` |
| Traceability | 106 rows | `python scripts/check_traceability.py --check` |
| Docs links | pass | `python scripts/check_docs_links.py` (125 files) |
| pip-audit | no known vulnerabilities | `uv run pip-audit` |
| npm audit | 0 vulnerabilities | `npm --prefix apps/web audit --audit-level=high` |
| Secret scan | pass | CI Secret scan job on the candidate |
| Restore drill | pass | row counts match for core tables + alembic |
| Reliability drill | pass | migration upgrade/downgrade/upgrade + 5 suites |
| Backup | script + drill | `deploy/backup/backup.sh`, `docs/runbooks/backup-restore.md` |

## Performance

| Metric | Budget | Measured |
|--------|--------|----------|
| Initial JS | < 250 KB gzip | 169.23 KB |
| FCR (9 Mbps / 150 ms, 5 runs) | < 1.5 s | **688 ms median** |
| Backtest 1y M15 | < 10 s | **6.61 s** |
| API p95, 5 concurrent | < 300 ms | **232.68 ms**, 0 errors in 200 requests |
| API p95, 10 concurrent | target < 300 ms | 1,176 ms (local stress; not release profile) |
| API p95, 20 concurrent | target < 300 ms | 3,140 ms (local stress; not release profile) |
| WS first snapshot p95 | < 1 s | 60–74 ms |
| WS ping p95 | < 1 s | 1.0–1.2 ms |

Rate limits were raised only for the load probe; production keeps the configured limits. The local
host runs the generator, API and Docker Postgres on 4 logical CPUs, so 10/20-concurrency numbers are
a local ceiling, not a VPS claim. The release profile used for the gate is 5 concurrent non-job
requests. T-011-11 must re-measure on the isolated VPS before the tag.

## Security, privacy, accessibility, UX

- Security review: no open critical/high; accepted low risks documented in
  [security-review](security-review.md).
- Privacy export/delete: [privacy](privacy.md) and integration tests pass.
- Accessibility: axe WCAG 2.1 AA + best practice 0 critical/serious; 44 px targets, keyboard, RTL,
  reduced motion and focus traps verified; manual screen-reader pass remains T-011-11.
- Design/copy review: [design-review](design-review.md); 43 E2E and screenshots in `docs/design/`.
- Docs/runbooks: [docs](docs.md); production deploy/rollback branches remain T-011-11.

## Release blockers (Q24/Q25)

The automated release candidate is technically green, but the live-trading scope recorded in
[Q24/Q25](../open-questions.md) is not implemented:

1. Per-instance risk, session and news settings are not persisted; the risk/sessions pages are
   standalone demos.
2. Platform risk ceilings are not flowing into a running RiskGuard.
3. The worker does not consume `flatten_requested`.
4. No production historical-candle provider is wired for admin re-sync (CSV-only today).

These are P13 live-acceptance requirements. Tagging `v1.0.0` **with live enabled** would claim a
capability that is not wired. Two safe paths:

- **A (recommended for a live-enabled 1.0.0)**: implement Q24/Q25 now, re-run this qualification,
  then stage and tag.
- **B (release-now option)**: ship 1.0.0 with live disabled by default, document live as P13, tag
  after the staging soak, and close Q24/Q25 before enabling the live flag.

No tag or deployment has happened. The owner must choose before T-011-11/T-011-12.
