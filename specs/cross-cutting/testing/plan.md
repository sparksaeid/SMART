# Implementation Plan: Testing and Quality

**Feature**: `cross-cutting/testing`
**Status**: Planned
**Constitution**: principle V

## Layout and markers

```
tests/
  unit/          pure, no Docker, fast
  property/      hypothesis invariants
  parity/        backtest vs replay/paper
  golden/        strategy/backtest fixtures
  contract/      provider/gateway contracts
  integration/   Postgres/Redis via Docker, marked integration
  security/      IDOR, scrubber, capability, auth
  faults/        live/worker fault injection
  performance/   marked slow, budget gates
  e2e/           Playwright (frontend)
```

- Default `pytest` runs unit/property/golden/contract/security; integration/performance are marked
  and run in CI with services or a separate job.
- `pytest-asyncio` auto mode; anyio only if a dependency requires it (avoid two async plugins).
- Hypothesis profiles: `ci` (100 examples) and `deep` (10k, nightly/manual); seeds stored on failure.
- Fixtures live under `tests/fixtures/` as small JSON/CSV/Parquet files; no secrets, no real data.

## Quality gates

- `ruff check` + `ruff format --check`; `mypy .` strict; frontend `eslint`, `tsc --noEmit`,
  `prettier --check`.
- Coverage: `pytest --cov` with package thresholds; a ratchet only moves up.
- Import boundaries: engine/sdk/risk cannot import apps or I/O; a custom test or import-linter.
- File/function size: review + a lightweight script warning (hard fail only for egregious cases).
- i18n key parity, traceability, constitution sync, gitleaks, pip-audit/npm audit.

## Fixtures and determinism

- Fixed UTC/timezone/locale in tests; inject clocks and UUIDs.
- Golden candles/trades are versioned; a change requires a changelog/version decision.
- MT5/news recordings are scrubbed; contract tests replay them without network.
- E2E uses a seeded backend fixture and a fake Telegram bootstrap; no real initData.

## CI

- Jobs: spec gates, python quality, frontend quality (when package exists), secret scan,
  integration (Postgres/Redis services), e2e (Playwright), performance (nightly/manual).
- Cache uv/npm; pin Python 3.12/Node 22; fail on warnings where configured.
- Coverage artifact + JUnit results uploaded; a failing gate blocks merge.
- Nightly deep property and dependency audit; a failure opens an issue, not a silent ignore.

## Flaky policy

- A flaky test is quarantined with an issue, owner and expiry (<= 14 days), excluded from the
  release gate but still reported.
- No `retries: 3` to hide flakiness; fix the root cause or quarantine explicitly.
- E2E waits use web-first assertions, not sleeps.

## Risks

- Slow integration suite: keep fixtures small, reuse containers, parallelize safely.
- Coverage gaming: assert behavior, not lines; review tests with the code.
- Brittle visual tests: snapshot components, not full pages; review diffs.
- External fixture drift: pin and scrub recordings; no live calls in CI.
