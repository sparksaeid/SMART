# Phase 6 verification - Accounts E2E

## T-006-16 - Accounts/positions/stats E2E

Status: done 2026-12-07
Files: `apps/web/e2e/accounts.spec.ts`,
`docs/design/p6-{en,fa}-{dark,light}-360-stats.png`.

Evidence:

| Check | Result |
|-------|--------|
| `npx playwright test e2e/accounts.spec.ts` | **4 passed** (fa/en x dark/light, 360 px) |
| `npx playwright test` | **12 passed** (8 backtest + 4 accounts) |
| `npm --prefix apps/web run test` | **104 passed** |
| `uv run pytest -m "not slow"` with local Postgres + Redis | **345 passed, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (280 source files) |
| `npm --prefix apps/web run lint` / `typecheck` / `build` / `format:check` | pass |

Flow:

1. `/accounts/add`: fill server/login/investor password, verify the fixture account, review the
   masked login/balance/leverage and save.
2. Positions: the fake account WebSocket delivers a EURUSD position; equity and floating P/L are
   visible.
3. History: the fixture deal list shows the same EURUSD buy with result/P&L.
4. Account detail: masked login and balance snapshot.
5. Statistics: KPI cards and the daily heatmap; a screenshot is stored per language/theme.
6. Delete: the confirmation sheet removes the fixture account and the list returns to the empty
   state.

The test mocks the API and WebSocket with deterministic fixtures and fails on page errors,
failed requests or console errors. The real terminal-backed validation/stream remain T-006-07b/
T-006-10b and need the owner's Aron demo credentials for the VPS check.
