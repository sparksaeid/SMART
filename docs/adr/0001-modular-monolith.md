# ADR-0001: Modular monolith, uv workspace and package boundaries

- Status: Accepted
- Date: 2026-12-04
- Deciders: Owner, engineering agent
- Requirements: SRS 4, 5, 6; NFR-003, NFR-007

## Context

Smart must ship as one deployable product on a single VPS, but the strategy engine, Risk Guard and
broker adapters must stay independently testable and replaceable. The SRS fixes a monorepo with
`apps/` and `packages/`.

## Decision

Use a single Git repository with a uv workspace:

- `apps/api`, `apps/bot`, `apps/worker` are deployable entry points.
- `packages/*` are libraries with explicit dependency direction.
- `packages/engine`, `strategy_sdk` and `risk` are pure and must not import apps or perform I/O.
- Python 3.12, one root lockfile, hatchling builds, `src/` layouts, `py.typed` in every package.
- Frontend lives in `apps/web` with its own npm lockfile and build.

Package boundaries are enforced in CI (import-linter or an equivalent custom test) and reviewed
in every feature.

## Consequences

- Simple local development and a single Compose deployment.
- No service mesh or distributed transactions; scaling is by workers/terminals, not microservices.
- A future split into services remains possible because ports and adapters are already explicit.
- The repository must stay small-file friendly; large modules are a review failure.

## Alternatives considered

- Microservices per domain: rejected for operational cost on one VPS and for a v1 team of one.
- A single Python package: rejected because engine purity and adapter isolation would erode.
- Separate repositories: rejected because atomic contracts/migrations are valuable at this stage.
