# Smart specifications

This is the Spec Kit workspace for Smart. Every agent starts with `AGENTS.md`, the
[constitution](000-constitution/constitution.md) and [state](state.json). The product source is
[docs/source/SRS-1.1.md](../docs/source/SRS-1.1.md); feature specs are the working contracts.

## Feature map (SRS section 25)

| # | Feature | Phase | Status |
|---|---------|-------|--------|
| 001 | [Foundations](001-foundations/spec.md) | P1 | planned |
| 002 | [Engine core](002-engine-core/spec.md) | P2 | planned |
| 003 | [Strategy SDK + Smart](003-strategy-sdk-smart/spec.md) | P3 | planned |
| 004 | [Market data](004-market-data/spec.md) | P4 | planned |
| 005 | [Backtest product](005-backtest/spec.md) | P5 | planned |
| 006 | [Accounts + monitor](006-accounts-monitor/spec.md) | P6 | planned |
| 007 | [Paper trading](007-paper-trading/spec.md) | P7 | planned |
| 008 | [Risk, sessions, news](008-risk-sessions-news/spec.md) | P8 | planned |
| 009 | [Versioning](009-versioning/spec.md) | P9 | planned |
| 010 | [Admin](010-admin/spec.md) | P10 | planned |
| 011 | [Hardening + release](011-hardening-release/spec.md) | P11-P12 | planned |
| 012 | [Live trading (flagged)](012-live-trading-flagged/spec.md) | P13 | planned |

Cross-cutting contracts:

- [Design system + UX](cross-cutting/design-system/spec.md)
- [i18n](cross-cutting/i18n/spec.md)
- [Security](cross-cutting/security/spec.md)
- [Testing](cross-cutting/testing/spec.md)
- [DevOps](cross-cutting/devops/spec.md)

## Workflow

1. Read the active feature's `spec.md`, `plan.md`, `tasks.md`.
2. Pick the first unchecked task in order. Tasks are small (<= ~1 hour, <= ~5 files).
3. For engine/risk/sessions/news/money changes, write the failing test first.
4. Implement, then run the gates in `AGENTS.md`.
5. Tick the task, record evidence, update `traceability.md` via the script, commit.
6. Update `state.json` at meaningful checkpoints.

Do not skip a phase gate. Do not start P(n+1) while a P(n) acceptance task is open.

## Status and decisions

- [State](state.json): current phase, feature, next action, release flags.
- [Traceability](traceability.md): generated requirement -> spec -> task -> test matrix.
- [Open questions](../docs/open-questions.md): owner decisions and safe defaults.
- [ADRs](../docs/adr/): accepted technical decisions.
- [Definition of Done](../docs/source/SRS-1.1.md): SRS section 26.

## Task format

```markdown
### T-001-01 - Short imperative title
- **Goal**: one outcome.
- **Files**: paths (<= 5).
- **Acceptance**: observable, testable result.
- **Test**: test file or command.
- **Requirements**: FR-xxx, NFR-xxx.
- **Depends**: T-... or none.
- **Parallel**: [P] when safe.
```

Task IDs use `T-<feature>-<nn>`; cross-cutting uses `T-DS-`, `T-I18N-`, `T-SEC-`, `T-TEST-`,
`T-OPS-`. A task is checked only with evidence; commit messages reference its requirement IDs.
