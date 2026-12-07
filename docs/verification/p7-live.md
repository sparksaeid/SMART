# Phase 7 verification - Live eligibility (T-007-09)

Status: done 2026-12-07
Files: `apps/api/src/smart_api/services/live_eligibility.py`,
`apps/api/src/smart_api/{routers/instances,schemas/instance,services/paper}.py`,
`apps/api/src/smart_api/models/strategy_instance.py`,
`migrations/versions/f6d3c9e52a41_live_eligibility.py`,
`apps/web/src/features/instances/{LiveGate,PaperDetail}.tsx`,
`apps/web/src/locales/{en,fa}.json`,
`tests/unit/api/test_live_eligibility.py`, `tests/integration/test_paper_api.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/unit/api/test_live_eligibility.py tests/integration/test_paper_api.py -q` | **7 passed** |
| `uv run pytest -m "not slow"` | **383 passed, 1 skipped, 1 deselected** |
| `npm --prefix apps/web run test -- --run` | **109 passed** |
| ruff / format / mypy / ESLint / tsc / build / Prettier / i18n | pass (722 keys) |

Behavior notes:

- `strategy_instances` gains `paper_run_seconds`, `paper_run_since`, `live_checklist_version` and
  `live_checklist_accepted_at` (reversible migration `f6d3c9e52a41`). Start records `since`;
  pause/stop add the elapsed seconds and clear it, so stopped wall time never counts.
- `evaluate()` is pure: `paper_days` uses accumulated plus current running time, `remaining_days`
  is exact, and `missing_items` reports `paper_days`, `checklist` and `risk_disclosure` in order.
  The checklist must match `CHECKLIST_VERSION`; risk disclosure is an accepted `Consent` row.
- `GET /instances/{id}/live-eligibility` returns eligible/days/remaining/missing plus the four
  localized checklist items. `POST /instances/{id}/live-checklist` is tenant-scoped, locks the row,
  rejects stale versions (409) and unacknowledged requests (422), audits the acceptance and is
  idempotent.
- `LiveGate` shows the running-day progress, remaining days and missing items, then a checklist with
  an explicit acknowledgement. After eligibility it states that live access is still gated and
  nothing was switched automatically; there is no auto-live path.
- `MIN_PAPER_DAYS` is the existing settings field (default 7) and is read per request.
