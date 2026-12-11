# Release 1.0.0 Qualification

**Date**: 2026-12-11
**Candidate**: the commit containing this report (CI run linked from the PR)
**Verdict**: automated gates **PASS**; Q24/Q25 are closed; the isolated staging soak **PASSED**
(24 h, 109 samples, no paper/API/bridge errors). Remaining gates are the owner-side
screen-reader/Telegram-client check and the T-011-12 tag.

## Mandatory suites

| Gate | Result | Evidence |
|------|--------|----------|
| Backend lint/format/types | pass | `uv run ruff check .`, `ruff format --check .`, `mypy .` |
| Backend tests | **516 passed, 2 skipped** | `uv run pytest` |
| Coverage | **85% total** | `docs/verification/coverage.json` |
| Engine / sessions / risk / news | **96.4% / 100% / 93.2% / 94.8%** | coverage JSON + focused sessions run |
| Frontend lint/format/types | pass | `npm --prefix apps/web run lint/format:check/typecheck` |
| Frontend unit | **138 passed** | `npm --prefix apps/web run test` |
| E2E | **44 passed** | `npm --prefix apps/web run e2e` |
| Build | pass | initial JS 169.58 KB gzip |
| i18n | **1,210 keys** | `python scripts/check_i18n_keys.py` |
| Traceability | 106 rows | `python scripts/check_traceability.py --check` |
| Docs links | pass | `python scripts/check_docs_links.py` (127 files) |
| API reference | 88 operations | `uv run python scripts/generate_api_docs.py` |
| pip-audit | no known vulnerabilities | `uv run pip-audit` |
| npm audit | 0 vulnerabilities | `npm --prefix apps/web audit --audit-level=high` |
| Secret scan | pass | CI Secret scan job on the candidate |
| Restore drill | pass | row counts match for core tables + alembic |
| Reliability drill | pass | migration upgrade/downgrade/upgrade + 5 suites |
| Backup | script + drill | `deploy/backup/backup.sh`, `docs/runbooks/backup-restore.md` |

## Performance

| Metric | Budget | Measured |
|--------|--------|----------|
| Initial JS | < 250 KB gzip | 169.58 KB |
| FCR (9 Mbps / 150 ms, 5 runs) | < 1.5 s | **696 ms median** |
| Backtest 1y M15 | < 10 s | **7.93 s** |
| API p95, 5 concurrent | < 300 ms | **250.15 ms**, 0 errors in 200 requests |
| API p95, 10 concurrent | target < 300 ms | 1,176 ms (local stress; not release profile) |
| API p95, 20 concurrent | target < 300 ms | 3,140 ms (local stress; not release profile) |
| WS first snapshot p95 | < 1 s | 60–77 ms |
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

## Q24/Q25 closure

Q24 and Q25 are now implemented and tested:

- Per-instance risk/session/news config is persisted, validated, clamped to platform caps and
  exposed through `GET/PUT /instances/{id}/config`; the Risk, Sessions and News screens edit the
  selected instance.
- The paper runtime re-reads platform caps every tick and builds `RiskGuard`, `SessionGate` and
  `NewsGate`; it consumes `flatten_requested` and records the stopped event.
- MT5 `copy_rates_range` and `Mt5MarketDataProvider` feed admin re-sync and the worker paper runtime;
  configuration is in `.env.example` under `MT5_DATA_*`.

Evidence: [Q24/Q25 closure](q24-q25.md), `tests/integration/test_instance_config.py`,
`tests/integration/test_paper_runtime.py`, `tests/unit/brokers/test_mt5_mapping.py` and
`apps/web/e2e/config.spec.ts`.

## Remaining gates before the tag

1. Owner-side screen-reader/Telegram-client pass (or explicit waiver); automated axe/keyboard/RTL
   checks are green in `docs/verification/staging-soak.md`.
2. T-011-12 changelog, `docs/releases/1.0.0.md`, final CI on the release commit and the annotated
   `v1.0.0` tag.
3. The VPS p95 was re-measured at **194 ms** (5 concurrent, 90 requests, 0 errors) during the soak.

Live order execution is still P13 by design; the release can be tagged after T-011-12, and
production enablement remains a separate owner-approved action. No tag or deployment has happened.
