# Phase 8 verification - Risk (T-008-01..03)

## T-008-01 - Risk profile schema and presets

Status: done 2026-12-08
Files: `packages/risk/src/smart_risk/{profile,presets,__init__}.py`,
`tests/unit/risk/test_profile.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/unit/risk/test_profile.py -q` | **23 passed** |
| `uv run pytest -m "not slow"` | **408 passed, 1 skipped, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (311 files) |

Behavior notes:

- Flat immutable `RiskProfile` covers sizing mode/value, per-trade and total open risk, global and
  per-symbol positions, max lots, daily/weekly loss and action, drawdown, trades/day, consecutive
  losses, spread/slippage, free-margin and margin-level floors, symbol allow/block lists, direction,
  mandatory SL and SL sanity, profit lock, Friday/weekend flat and preset name.
- `__post_init__` validates every numeric bound and cross-field rule (total >= per-trade,
  weekly >= daily, per-symbol <= global, fixed lots <= max lots, SL min <= max, symbols cannot be
  both allowed and blocked) with `RiskProfileError(field, reason)`. Symbols are normalized.
- Safe/Standard/Aggressive presets are ordered by risk and round-trip through
  `to_dict`/`from_dict`. `RiskCaps` defines explicit platform ceilings/floors; `clamp` reports every
  changed field and keeps the result internally valid, including dependent position limits.
- `apply_preset` merges overrides then clamps, so a 7% request becomes the 2% hard cap with a
  `ClampedField` explanation for the UI.

## T-008-02 - Risk Guard core

Status: done 2026-12-08
Files: `packages/risk/src/smart_risk/{guard,limits,__init__}.py`,
`tests/unit/risk/test_guard.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/unit/risk/test_guard.py tests/unit/risk/test_profile.py -q` | **42 passed** |
| `uv run pytest -m "not slow"` | **427 passed, 1 skipped, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (314 files) |

Behavior notes:

- `RiskGuard(profile, caps)` clamps the profile before any decision. `check(intent, spec, state,
  price)` accepts every non-`Open` intent and evaluates entries in a fixed order: symbol
  allow/block, direction, Friday/weekend, stop presence/sanity, spread/slippage, position limits,
  daily/weekly loss, drawdown, trade count, consecutive losses, margin level, sizing/margin.
- Fixed lots, risk percent (reusing engine `size_position`) and fixed money sizing are supported.
  Effective lots are rounded down to the broker step, capped by profile/spec lots, per-trade risk
  and remaining total-open risk; rejects are typed by `RiskReason`.
- Decisions return the effective quantity, risk amount and risk percent; every accepted/modified
  entry stays within the clamped per-trade and total-open caps. Hard caps are applied before the
  first check.

## T-008-03 - Risk decisions, reasons and pause/resume

Status: done 2026-12-08
Files: `packages/risk/src/smart_risk/reasons.py`,
`apps/api/src/smart_api/{models/risk,services/risk}.py`,
`migrations/versions/b8f5d1a63c52_risk_decisions.py`,
`tests/unit/risk/test_reasons.py`, `tests/integration/test_risk_pause.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/unit/risk tests/integration/test_risk_pause.py -q` | **45 passed** |
| `uv run pytest -m "not slow"` | **430 passed, 1 skipped, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (320 files) |

Behavior notes:

- `risk_decisions` stores tenant/instance-scoped action, reason, quantity, risk percent/amount and a
  JSON context payload. `strategy_instances` gains `risk_paused_at` and `risk_pause_reason`
  (reversible `b8f5d1a63c52`).
- Every `RiskReason` has an en/fa template; `risk_message` formats symbol/limit context. Message
  coverage and formatting are tested for the full enum.
- Account-level triggers (daily/weekly loss, drawdown, consecutive losses, margin level) move a
  running instance to `paused`, set the marker, write a `risk.pause` audit row and emit a critical
  `risk_guard_triggered` notification through the existing preference policy.
- `POST /instances/{id}/resume` requires the risk-pause marker and clears it explicitly, restoring
  running state without auto-resuming; a second resume is 409. `GET /instances/{id}/risk-decisions`
  returns localized decision messages.

## T-008-09 - Risk profile form

Status: done 2026-12-08
Files: `apps/web/src/features/risk/{RiskProfileForm,types}.tsx`,
`apps/web/src/app/pages/RiskProfilePage.tsx`, `apps/web/src/app/router.tsx`,
`apps/web/src/app/pages/MorePage.tsx`, `apps/web/src/locales/{en,fa}.json`.

Evidence:

| Check | Result |
|-------|--------|
| `npm --prefix apps/web run test -- --run` | **118 passed** (3 new risk tests) |
| `npm --prefix apps/web run lint` / `typecheck` / `build` / `format:check` | pass |
| `python scripts/check_i18n_keys.py` | pass (813 keys) |

Behavior notes:

- `/risk` (linked from More) renders one flat form: Safe/Standard/Aggressive presets, sizing mode and
  value, all risk/loss/position/lot/spread/margin limits, loss action, direction, stop-loss rules,
  profit lock, Friday/weekend switches with time, and comma-separated allow/block symbols.
- A local clamp mirrors the platform caps; any value above a ceiling or below a floor shows a
  warning banner with `requested → effective` for each changed field before save.
- Errors, units and preset names are fa/en (813 keys); logical spacing keeps the same component
  tree valid in RTL. `shortcut:` the page currently saves locally; `GET/PUT /risk-profiles`
  persistence is scheduled with the instance-settings wiring.
