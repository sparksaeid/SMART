# Phase 7 verification - Notifications, parity and E2E (T-007-10)

Status: done 2026-12-07
Files: `apps/bot/src/smart_bot/notifications.py`,
`apps/worker/src/smart_worker/{jobs/notify,paper/recorder}.py`,
`apps/api/src/smart_api/services/paper.py`,
`tests/unit/test_notifications.py`, `tests/parity/test_paper_parity.py`,
`apps/web/e2e/paper.spec.ts`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest -m "not slow"` | **385 passed, 1 skipped, 1 deselected** |
| `npm --prefix apps/web run test -- --run` | **109 passed** |
| `npm --prefix apps/web run e2e` | **16 passed** (4 paper scenarios at 360px, fa/en x dark/light) |
| ruff / format / mypy / ESLint / tsc / build / Prettier / i18n | pass (722 keys) |

Behavior notes:

- Paper recorder emits `position_opened`/`position_closed` notifications for the trade owner,
  reusing the worker delivery policy: disabled types are suppressed and quiet hours set
  `deliver_after`. API pause/stop emits `instance_paused`/`instance_stopped` through the existing
  `create_notification` service, so user preferences apply. `instance_stopped` is critical and
  bypasses quiet hours.
- Bot copy covers the four paper notifications in fa/en with a deep link button. `render_paper_notification`
  is pure and tested for both languages.
- Parity test feeds the same OHLC fixture as quotes into `PaperRunner` and candles into the batch
  `Simulator` with the same initial balance. Bars, order ids/statuses, every event payload and the
  final account match exactly (zero diffs).
- Paper E2E visits `/instances/:id`, sees the PAPER badge, streamed position/decision, stops with
  confirmation, acknowledges the live checklist and saves a screenshot for en/fa x dark/light at
  360px. No page or request errors.
