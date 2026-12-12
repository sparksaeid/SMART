# AGENTS.md - Smart

Canonical instructions for every AI agent working in this repository. Read this file, the
constitution and `specs/README.md` before changing anything. User-facing answers may be Persian;
code, comments, docs, specs and commits are English.

## Read first (in order)

1. `specs/000-constitution/constitution.md` (mirrored at `.specify/memory/constitution.md`)
2. `specs/README.md` and `specs/state.json`
3. The active feature's `spec.md`, `plan.md`, `tasks.md`
4. `docs/source/SRS-1.1.md` when the feature contract is unclear

## Non-negotiable rules

1. **Codebase Memory is mandatory.** Use `codebase-memory-mcp` graph tools before grep/glob for
   structural discovery. Check the graph project and index freshness. If the MCP server or its
   index is unavailable, STOP development and report the exact blocker. Do not silently develop
   with grep only. Targeted source reads and grep are allowed for literals, configs and gaps.
2. **Spec Kit is mandatory.** Work in this order: constitution, specify, clarify, plan, tasks,
   analyze, implement. One task at a time. No feature code without an accepted spec/plan/task.
   Ambiguities go to `docs/open-questions.md` with the safest default.
3. **Small files.** One concern per file. Target < 150 lines per doc/spec, < 300 lines per code
   file, < 40 lines per function. Split before it grows.
4. **Ponytail (full).** Build the smallest complete change. No speculative abstraction, config,
   dependency or "for later" code. Use the installed stack first. Add a `shortcut:` comment for a
   known limit.
5. **Professional engineering.** Investigate before changing, keep contracts and evidence
   aligned, use Conventional Commits, and report what was actually verified. Never claim a gate
   or release without evidence.
6. **UI uses the design system.** Load the `ui-ux-pro-max` skill for design work and follow SRS
   section 16 plus `specs/cross-cutting/design-system/`. Premium fintech quality; fa/RTL and
   en/LTR are both first-class; no AI-slop UI.
7. **Semver releases.** `1.0.0` is released; every production change ships as a semver release.
   Bump the product version, update `CHANGELOG.md` and `docs/releases/X.Y.Z.md`, run CI, create a
   signed annotated `vX.Y.Z` tag and deploy only tagged images. No untagged production changes.
   Follow `docs/runbooks/release-semver.md`.
8. **Production deploy is gated.** The VPS is reachable and runs the live `signal-trader` stack;
   production deploys require a tagged release and explicit owner approval. All changes are
   additive and isolated.
9. **VPS isolation.** The VPS `185.110.189.121` also runs the live `signal-trader` stack. Never
   restart, stop, prune or edit it. Use `ssh smart-agent` and follow
   `docs/runbooks/vps-isolation.md`. All changes are additive and isolated.
10. **Language.** English identifiers, comments, docs, commits, logs and API errors. UI copy is
    Persian and English only. No hard-coded UI strings.

## Per-change workflow (professional engineering)

1. **Establish current state**: read the active spec/task, `git status`, and the Codebase Memory
   project/index freshness. Do not change code you have not located and understood.
2. **Scope**: read the touched code and list callers, tests, fixtures, config and data affected.
   Identify user/data/security risks before editing.
3. **Plan**: if the contract changes, update the feature spec/plan first. Split any task larger
   than ~1 hour or ~5 files. Record new ambiguities in `docs/open-questions.md`.
4. **Test first** for engine, risk, sessions, news and money paths. For other changes add the
   smallest meaningful test or assert-based check.
5. **Implement the smallest complete change** (ponytail). No unrelated cleanup, speculative
   abstraction or new dependency. Preserve existing contracts unless the spec changes.
6. **Verify** with the commands below plus the task's manual checks. Record exact evidence,
   failures, fixes and untested conditions. Never weaken a guard to get a pass.
7. **Update artifacts**: tick the task, update traceability/state, and add an ADR if a material
   decision changed.
8. **Commit** one coherent Conventional Commit with requirement IDs. Commit, release and deploy
   are separate gates: a commit is not a release, and no deploy happens before `v1.0.0`.

## Build order (SRS section 24)

P0 spec workspace -> P1 foundations -> P2 engine core -> P3 strategy SDK + Smart -> P4 market
data -> P5 backtest product -> P6 accounts/monitor (Wine/MT5 spike) -> P7 paper trading ->
P8 risk/sessions/news UX -> P9 versioning -> P10 admin -> P11 hardening -> P12 release 1.0.0 ->
P13 live trading acceptance. Do not skip a phase gate.

## Commands

```powershell
# Backend (after P1 scaffold)
uv sync --all-packages --dev
uv run ruff check .
uv run ruff format --check .
uv run mypy .
uv run pytest

# Spec gates
python scripts/sync_constitution.py --check
python scripts/check_traceability.py --check
python scripts/check_i18n_keys.py

# Frontend
npm --prefix apps/web ci
npm --prefix apps/web run lint
npm --prefix apps/web run typecheck
npm --prefix apps/web run test
npm --prefix apps/web run build

# Local services
docker compose -f compose.yaml up -d
```

## Repository map

- `specs/` - Spec Kit workspace, traceability and state
- `docs/` - architecture, ADRs, open questions, source SRS, runbooks
- `apps/api`, `apps/bot`, `apps/worker` - FastAPI, aiogram, arq entry points
- `apps/web` - React Telegram Mini App
- `packages/engine` - pure backtest/paper/live engine (no I/O)
- `packages/strategy_sdk` - strategy contracts
- `packages/strategies` - versioned developer-authored strategies
- `packages/brokers`, `marketdata`, `news` - ports and adapters
- `packages/risk` - independent Risk Guard
- `packages/core` - config, logging, crypto, shared types
- `tests/` - cross-package unit, property, parity, integration, e2e
- `deploy/`, `docker/` - Compose, Caddy and container assets

## Definition of Done

SRS section 26. A task is done only when acceptance criteria, tests, lint, types, i18n checks and
relevant manual checks pass; evidence is recorded; the task is ticked; traceability is updated;
and one Conventional Commit contains the coherent change.

## Do not touch

- **SMART 2** - the owner's previous project, now named SMART 2. It lives at
  `D:\SF\Projects\SMART 2` (and an archived worktree at
  `C:\Users\f\.codex\worktrees\phase6-ui\SMART`). The owner confirmed on 2026-12-04 that this
  repository is a separate new product. Do not read, edit, delete, migrate or reuse its code,
  specs, database or deployment without an explicit owner request.
- The `signal-trader` stack on the VPS (containers, volumes, `/home/signal`, its Caddy block,
  systemd units, Wine/MT5 processes).
- Real secrets, real broker credentials and real Telegram tokens in git. Use `.env` (ignored).
