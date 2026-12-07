# Phase 8 verification - News gate and calendar UI (T-008-08, T-008-10)

## T-008-08 - NewsGate and coverage

Status: done 2026-12-08
Files: `packages/news/src/smart_news/gate.py`, `tests/unit/news/test_gate.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/unit/news -q` | **17 passed** |
| `uv run pytest -m "not slow"` | **454 passed, 1 skipped, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (332 files) |

Behavior notes:

- `NewsSettings` holds enable, impact set, minutes before/after, protect-open-positions, manual
  currencies and instance symbols. Defaults protect high-impact events ±30 minutes.
- `NewsGate.evaluate(now, settings)` blocks only while inside a matching event window
  (`start <= now < end`), ignores non-selected impacts/currencies, and returns the affecting events,
  latest block end, next future event and the protect action.
- Currencies derive from symbols (`EURUSD` -> EUR/USD, `XAUUSD` -> XAU/USD) unless manually
  overridden. `history_available=False` (or disabled news) returns `applied=false` so the backtest
  can show the "not applied (no data)" banner instead of silently filtering.
- Tests cover boundaries, impact/currency filters, overlapping events, protection, disabled/missing
  history and symbol derivation.

## T-008-10 - News page and API

Status: done 2026-12-08
Files: `apps/web/src/features/news/*`, `apps/web/src/app/pages/NewsPage.tsx`,
`apps/web/src/app/router.tsx`, `apps/web/src/app/pages/MorePage.tsx`,
`apps/api/src/smart_api/{routers/news,schemas/news}.py`,
`tests/integration/test_news_api.py`, `apps/web/src/locales/{en,fa}.json`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/integration/test_news_api.py -q` | **1 passed** |
| `uv run pytest -m "not slow"` | **455 passed, 1 skipped, 1 deselected** |
| `npm --prefix apps/web run test -- --run` | **121 passed** (3 news tests) |
| ESLint / tsc / build / Prettier / i18n | pass (838 keys) |

Behavior notes:

- `GET /news?from=&to=&currency=&impact=&affects_only=` returns the global calendar for the range,
  marks each event `affects` from the user's active paper/live instance symbols and filters
  accordingly; `GET /news/health` reports healthy/stale/degraded from the sync state.
- `/news` groups events by UTC day, shows local time, currency and impact chips, forecast/previous,
  actual results, an "Affects me" badge, a live next-high-impact countdown and a degraded/stale
  calendar banner.
- Currency chips, impact filter and the affects switch re-query the API; countdown is absolute-time
  based, so it stays correct across timezones. All copy fa/en with logical spacing for RTL.
