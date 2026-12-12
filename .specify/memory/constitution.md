<!-- GENERATED FILE - DO NOT EDIT.
     Source: specs/000-constitution/constitution.md
     Regenerate: python scripts/sync_constitution.py -->

# Smart Constitution

This constitution is the highest project authority after the SRS. It is written in English
because all code, comments, documentation and commit messages are English. User-facing UI is
Persian (fa, RTL) and English (en, LTR).

## Core Principles

### I. Specification before code (NON-NEGOTIABLE)

Every material change MUST trace to a user outcome in the SRS or an approved feature spec. Work
MUST follow the Spec Kit order: constitution, specify, clarify, plan, tasks, analyze, implement.
No implementation starts without an accepted spec, an accepted plan and an ordered task.

- Requirements use stable IDs (`FR-xxx`, `NFR-xxx`, `SEC-xxx`, `UX-xxx`) and MUST be traceable
  from spec to task to test (`specs/traceability.md`).
- Ambiguities MUST be recorded in `docs/open-questions.md` with the safest default, never guessed
  silently.
- The SRS at `docs/source/SRS-1.1.md` is the product source of truth; feature specs are the
  working contract. A conflict is resolved in favour of the newer explicit owner decision.

Rationale: a mid-strength model working alone must never invent product or trading behaviour.

### II. One pure engine, one execution path

Backtest, paper and live MUST execute the same strategy code, indicators, risk rules, session
rules and cost model. Only clocks, data sources and execution adapters may differ.

- `packages/engine`, `packages/strategy_sdk` and `packages/risk` MUST be deterministic pure
  libraries: no network, database, filesystem, environment, logging or wall-clock access.
- Strategies receive a read-only context and return intents; the engine owns execution,
  bookkeeping, costs and risk enforcement.
- Look-ahead is forbidden. `Context` exposes only closed bars available at the engine clock.
- A strategy MUST NOT be able to bypass the Risk Guard or call a broker directly.
- State that must survive a restart MUST be serializable through the SDK contract.

Rationale: parity between research and reality is the core product promise.

### III. Financial correctness is non-negotiable

- Money, prices at the money boundary, lots, P&L, balances and equity MUST use `Decimal` or
  integer minor units. Binary floats MUST NOT be used for financial values.
- Indicators MAY use NumPy floats internally, but their outputs MUST be converted to `Decimal`
  before they affect an order, position or account value.
- Position sizing, margin, lot step/min/max, contract size, pip size, tick value, spread,
  commission and swap MUST be applied per symbol from versioned contract specs.
- Orders MUST be idempotent and MUST be persisted before submission. An unknown result retains
  risk and is reconciled; it MUST NOT be blindly resubmitted.
- Broker, paper and backtest outcomes MUST remain distinguishable in storage and UI.

Rationale: silent rounding or float drift is a real financial loss.

### IV. Security, privacy and tenant isolation

- Telegram `initData` MUST be verified server-side on every session start with a constant-time
  HMAC comparison and a freshness check. Client-supplied user IDs are never trusted.
- Broker credentials MUST be envelope-encrypted (AES-256-GCM data key wrapped by a master key
  outside the database). Plaintext credentials exist only in memory for the shortest time.
- Secrets MUST never appear in logs, errors, traces, analytics, crash reports or git. A central
  scrubber and secret-scanning CI gate are mandatory.
- Every user-owned query MUST be scoped by `user_id` in the repository layer. Cross-tenant access
  tests are mandatory for every endpoint.
- Monitor mode MUST be read-only at the gateway level. Live trading additionally requires the
  feature flag, trade credentials, explicit consent and Risk Guard approval.
- Minimum data collection, export, deletion and audit logging follow SEC-001..SEC-012.

Rationale: the product handles other people's brokerage accounts and money.

### V. Evidence-based verification

- A task is done only when its acceptance criteria, tests, lint, type-check and relevant manual
  checks pass. A passing narrow test is not evidence of broader acceptance.
- Engine, Risk Guard, Sessions and News gates MUST be tests-first. Property tests, golden tests,
  look-ahead canaries and backtest/replay parity tests are mandatory.
- Every fixed bug gets a regression test. Security and data-integrity fixes get an explicit
  failure case.
- Tests MUST NOT call a real broker, real Telegram API or paid data provider. Integration tests
  use disposable local services and synthetic data only.
- Coverage targets: engine/risk/sessions/news >= 90 % lines; overall >= 80 %.
- Claims in README, release notes or chat MUST match the evidence actually collected.

Rationale: financial software cannot rely on "it looks right".

### VI. Professional UX is a correctness requirement

- The UI MUST follow the design system, tokens, typography, motion and screen specifications in
  SRS section 16 and `specs/cross-cutting/design-system/`.
- The quality bar is a premium fintech product, not an admin template. No generic gradients,
  emoji icons, placeholder data, inconsistent spacing or unexplained controls.
- Persian/RTL and English/LTR MUST both be first-class, including logical CSS properties,
  mirrored directional icons, tabular numbers and locale-aware digits.
- Every screen MUST define loading, empty, error, offline and reduced-motion states.
- Accessibility: WCAG AA contrast, 44 px touch targets, keyboard/focus order, screen-reader
  labels, no color-only meaning.
- Performance budgets: first contentful render < 1.5 s on 4G; initial JS < 250 KB gzip.

Rationale: the SRS makes UI/UX equal to correctness, not a late polish step.

### VII. Small, modular, no over-engineering

- One concern per file. Target < 150 lines per spec/doc, < 300 lines per code file, < 40 lines
  per function. Exceptions need a comment and reviewer approval.
- The architecture is a modular monolith with explicit ports and adapters. Boundaries MUST NOT
  be crossed for convenience.
- Build the smallest complete change that satisfies the requirement. No speculative abstraction,
  config flag, dependency or "for later" code. Use the installed stack before adding anything.
- Comments explain only why the code cannot show. Identifiers and docs are English.
- Every feature is developed on a short-lived branch and merged with a Conventional Commit.
- Every production change ships as a semantic-version release. MAJOR is a breaking contract, MINOR a
  backward-compatible feature and PATCH a backward-compatible fix. Bump the product version, update
  the changelog/release note, run the gates, create a signed annotated `vX.Y.Z` tag and deploy only
  tagged images. No untagged production changes, including hotfixes.

Rationale: small files and lazy solutions keep a mid-strength model and future maintainers fast.

## Additional Constraints

- Fixed stack: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 async, Alembic, PostgreSQL 16,
  Redis 7, arq, aiogram 3, uv; React 18 + TypeScript strict, Vite, TailwindCSS, Framer Motion,
  TanStack Query, Zustand, React Router, react-i18next, Lightweight Charts, Zod. Changes require
  an ADR in `docs/adr/`.
- Docker Compose on a single Ubuntu 24 VPS, Caddy for HTTPS. The VPS is shared with the live
  `signal-trader` stack: all changes MUST be additive and isolated (separate directory, compose
  project, ports, database volume and Caddy site block). Never restart or prune shared services.
- Production deployment requires a tagged semver release and explicit owner approval. `1.0.0` and
  `1.0.1` are deployed; development uses local services and synthetic data.
- Live trading remains disabled until P13 acceptance; `LIVE_TRADING_ENABLED=false` is the production
  default and MUST always be a safe, tested fallback.
- No MetaApi, MT4, payments, copy-trading, social features or AI strategies in 1.0.0.
- Public repository publication requires an explicit owner decision; default is private.

## Development Workflow & Quality Gates

1. Read `AGENTS.md`, this constitution, `specs/README.md`, `specs/state.json` and the active
   feature's `spec.md`, `plan.md`, `tasks.md`.
2. Use Codebase Memory for structural discovery. If it is unavailable, stop development and
   report the exact blocker; do not silently fall back to grep-only development.
3. Pick the next unchecked task. Keep it <= ~1 hour and <= ~5 files. Split it if larger.
4. Write or update the failing test first where the task touches engine, risk, sessions, news or
   money. Then implement.
5. Run: `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy .`,
   `uv run pytest`, `python scripts/check_traceability.py --check`, frontend lint/type/test/build
   when `apps/web` exists.
6. Update the task checkbox, evidence/verification notes and traceability. Update an ADR when a
   decision changed.
7. Commit one coherent change with a Conventional Commit referencing requirement IDs, e.g.
   `feat(engine): add simulated execution model (FR-050, EN-1)`.

Definition of Done is SRS section 26. A checked task without evidence is not done.

## Governance

- This constitution supersedes local habits and generated templates. The SRS and explicit owner
  decisions supersede this constitution when they conflict; record the conflict and the amendment.
- Amendments require a written proposal in `docs/adr/`, a version bump (SemVer), and an update
  to this file and its generated Spec-Kit mirror.
- Version policy: MAJOR for removed or redefined principles, MINOR for a new principle or
  materially expanded guidance, PATCH for clarifications.
- Every feature review MUST verify compliance with principles I-VII. Unjustified complexity MUST
  be removed before merge.
- The generated mirror `.specify/memory/constitution.md` is read-only. Edit only
  `specs/000-constitution/constitution.md` and run `python scripts/sync_constitution.py`.

**Version**: 1.1.0 | **Ratified**: 2026-12-04 | **Last Amended**: 2026-12-12
