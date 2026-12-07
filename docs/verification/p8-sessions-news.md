# Phase 8 verification - Sessions and news (T-008-04..07)

## T-008-04 - Sessions and DST-safe gates

Status: done 2026-12-08
Files: `packages/engine/src/smart_engine/sessions.py`,
`tests/unit/engine/test_sessions_dst.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/unit/engine/test_sessions_dst.py -q` | **6 passed** |
| `uv run pytest -m "not slow"` | **436 passed, 1 skipped, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (322 files) |

Behavior notes:

- `SessionConfig` is IANA-zone based (`ZoneInfo` validated at construction) with per-weekday
  `SessionWindow`s, optional `close_positions`, Friday-late and Sunday-open toggles. A window with
  equal start/end is a full day; `end < start` crosses midnight and is resolved from the previous
  weekday.
- `SessionGate.evaluate(now, previous=...)` returns `is_open`, reason, local time and
  `force_close`. The close flag fires only when the prior evaluated moment was inside a
  `close_positions` window, so entries can be blocked without flattening for other windows.
- Presets cover Tokyo, London, New York, London/New York overlap and 24x5; `split_window` gives
  same-day timeline pieces. DST tests prove New York 09:00 stays 09:00 with UTC offsets -5/-4 and
  midnight-crossing windows resolve on the following day.

## T-008-05 - Sessions timeline UI

Status: done 2026-12-08
Files: `apps/web/src/features/sessions/*`, `apps/web/src/app/pages/SessionsPage.tsx`,
`apps/web/src/app/router.tsx`, `apps/web/src/app/pages/MorePage.tsx`,
`apps/web/src/locales/{en,fa}.json`.

Evidence:

| Check | Result |
|-------|--------|
| `npm --prefix apps/web run test -- --run` | **115 passed** (6 new session tests) |
| `npm --prefix apps/web run lint` / `typecheck` / `build` / `format:check` | pass |
| `python scripts/check_i18n_keys.py` | pass (761 keys) |

Behavior notes:

- `/sessions` (linked from More) offers Tokyo/London/New York/overlap/24x5 presets, an IANA
  timezone selector and a 7-day, 24-hour timeline. The timeline renders clock-hour cells, a live
  current-time marker, active windows, one-window vs overlap colouring and a legend.
- Cross-midnight windows are split for display and attributed to the following weekday segment;
  the active-window card states whether it blocks entries only or also closes positions.
- The per-weekday editor supports multiple windows, time fields, the close-at-end switch, add and
  remove. Every string is fa/en (761 keys) with logical spacing, so the same tree passes RTL and
  LTR.

## T-008-06 - News provider and normalization

Status: done 2026-12-08
Files: `packages/news/src/smart_news/{normalize,provider,__init__}.py`,
`tests/unit/news/{test_normalize,test_provider}.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/unit/news -q` | **12 passed** |
| `uv run pytest -m "not slow"` | **448 passed, 1 skipped, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (326 files) |

Behavior notes:

- `NewsEvent` normalization requires a title, 3-letter currency, high/medium/low impact and a
  timezone-aware ISO timestamp; it converts to UTC, maps `country` to currency, creates a stable
  hash id, dedupes and sorts. Malformed rows fail with `NewsSchemaError(field, reason)`.
- `ForexFactoryFeed` is the keyless adapter (Forex Factory weekly JSON) with a 30-minute cache TTL,
  configurable retries/backoff and typed `NewsProviderError` after exhaustion. A malformed payload
  is retried and finally rejected; a cached payload is re-normalized so schema fixes apply.
- Tests use injected fetch/clock/sleep: cache avoids the second fetch until TTL, retries recover,
  exhaustion is typed and malformed feeds never reach callers.

## T-008-07 - News sync job and health

Status: done 2026-12-08
Files: `apps/worker/src/smart_worker/jobs/news_sync.py`,
`apps/api/src/smart_api/models/news.py`,
`migrations/versions/c9a6e2b74d63_news.py`, `tests/integration/test_news_sync.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/integration/test_news_sync.py -q` | **1 passed** |
| `uv run pytest -m "not slow"` | **449 passed, 1 skipped, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (330 files) |

Behavior notes:

- `news_events` stores the normalized global calendar with a unique `event_id`, UTC time, currency,
  impact, values, revision and source; `news_sync_state` is a singleton health row (reversible
  `c9a6e2b74d63`).
- `DatabaseNewsRepository.upsert` inserts new events, leaves identical rows unchanged and bumps
  `revision` only when content changes, so repeated syncs are idempotent.
- `NewsSyncJob` records attempts/results; a provider failure marks `degraded` with the error and
  preserves the last success. `health()` reports healthy/stale (>2h)/degraded with event count and
  timestamps; the next success recovers.
- `news_sync_task` is the arq entrypoint; the worker uses the keyless provider from T-008-06.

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
