# ADR-0002: Spec Kit workspace and constitution mirror

- Status: Accepted
- Date: 2026-12-04
- Requirements: SRS 0, 25; constitution principle I

## Context

The owner requires the official Spec Kit workflow and structure. The SRS fixes the feature tree
under `specs/`, including `specs/000-constitution/constitution.md`. Spec Kit commands read the
constitution from `.specify/memory/constitution.md`, and its scripts resolve templates from
`.specify/`.

## Decision

- Keep the canonical constitution at `specs/000-constitution/constitution.md`.
- Generate `.specify/memory/constitution.md` from it with `scripts/sync_constitution.py`.
  The mirror carries a "generated, do not edit" header; CI and pre-commit fail on drift.
- Vendor the standard Spec Kit 1.2.3 templates and PowerShell scripts under `.specify/` so the
  workflow works offline and consistently. Do not vendor project-specific old state.
- Feature directories follow SRS 25: `001-foundations` through `012-live-trading-flagged` plus
  `cross-cutting/*`. Each has `spec.md`, `plan.md` and `tasks.md`; checklists may be added per
  feature when useful.
- `.specify/feature.json` points at the active feature but is machine-local and ignored by git.

## Consequences

- Both the SRS path and the Spec Kit tooling work; there is exactly one editable constitution.
- A generated file exists in git; the sync check keeps it honest.
- The workspace is portable to another harness because canonical artifacts are plain Markdown.

## Alternatives considered

- Only `.specify/memory/constitution.md`: violates the SRS tree.
- Only `specs/000-constitution/constitution.md`: Spec Kit commands cannot resolve it.
- A symlink: unreliable on Windows checkouts and in CI.
- Two hand-edited copies: guaranteed drift.
