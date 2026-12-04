# Cross-Cutting Specification: DevOps and Operations

**Feature**: `cross-cutting/devops`
**Status**: Planned
**Source**: SRS 5, 18, 21; NFR-001, NFR-003, NFR-004, NFR-008, NFR-011, SEC-008, SEC-009
**Input**: Reproducible local development, CI, containers, observability, backups, deployment and
rollback on a single Ubuntu VPS shared with the live `signal-trader` product.

## Why

A financial service must be reproducible, observable and recoverable. The shared VPS and the
no-deploy-before-1.0.0 rule make isolation and release gates non-negotiable.

## User stories

### US-1: Develop and test locally (P1)

A new developer runs one Compose command for Postgres/Redis, one uv command for the backend and one
npm command for the web app, with documented versions and no manual database steps.

**Independent test**: A clean checkout reaches a passing unit test and a running API/web shell using
only the README commands.

### US-2: Trust CI and images (P1)

CI runs the same gates locally and in GitHub Actions; images are minimal, non-root and pinned; the
same image is promoted, not rebuilt.

**Independent test**: CI is green from a clean cache; an image digest is recorded with the commit.

### US-3: Observe and recover (P2)

The service exposes health/readiness/metrics and structured logs; a nightly backup can be restored;
a failed deploy rolls back with one command.

**Independent test**: Health reflects dependency state; a restore and a rollback drill pass.

### US-4: Deploy without touching the other product (P2)

Smart runs in its own directory, Compose project, ports, database volume and Caddy site block; the
`signal-trader` stack is never restarted, pruned or edited.

**Independent test**: `docker compose config` shows isolated names/ports; a Caddy validation keeps
the existing block; no shared service is restarted.

## Requirements

- **NFR-001**: 99.5 % availability target, documented recovery steps, health checks and graceful
  shutdown.
- **NFR-003**: Stateless API, horizontally scalable workers, no singleton assumptions; per-instance
  sharding path for terminals.
- **NFR-004**: Structured JSON logs with request/user/instance ids; `/healthz`, `/readyz`, `/metrics`;
  queue/terminal/feed metrics.
- **NFR-008**: README, architecture, ADRs, runbooks (deploy, rollback, key rotation, restore,
  incident, VPS isolation), API docs and a strategy authoring guide.
- **NFR-011**: `docker compose up` brings the stack; migrations automated; one-command rollback;
  zero-downtime-ish rolling restart.
- **SEC-008**: Secrets via env/secret files, mode 600, never in git/images/logs; gitleaks.
- **SEC-009**: Pinned lockfiles, dependency audits, minimal non-root images, pinned base digests.
- Every container has a healthcheck, resource limits and a restart policy.
- Backups: nightly `pg_dump` + candle snapshot to off-server storage; restore documented and tested.
- Deployment is forbidden before `v1.0.0` and owner approval; all VPS changes are additive.

## Acceptance scenarios

1. **Given** a clean checkout, **When** the README commands run, **Then** Postgres/Redis start, the
   API is healthy and the web shell builds.
2. **Given** a failed readiness check, **When** the orchestrator probes, **Then** traffic is not
   routed and the failure is visible in logs/metrics.
3. **Given** a deployment, **When** migrations fail, **Then** the deploy stops before switching
   traffic and the previous version keeps serving.
4. **Given** a rollback, **When** the command runs, **Then** the previous image/migration state is
   restored and health passes.
5. **Given** a restore drill, **When** the nightly backup is restored to a disposable DB, **Then**
   health and a sample backtest pass.
6. **Given** the shared VPS, **When** Smart is deployed later, **Then** the `signal-trader` stack is
   untouched and its Caddy block still validates.

## Success criteria

- One-command local setup and one-command rollback, both tested.
- Health/readiness/metrics reflect dependencies and are used by Compose/Caddy.
- Backup/restore drill within the target RTO; results recorded.
- No secret in images/history; audits clean.
- Isolated Compose project/ports/volumes/site block verified by config and a smoke test.

## Out of scope

Kubernetes, multi-region, autoscaling, a service mesh, a paid observability stack (Sentry/Grafana
optional per Q17). Single-VPS Compose is the 1.0.0 target.

## Assumptions and dependencies

- The owner provides the domain/DNS and VPS access at release time (Q7).
- The VPS has Docker/Caddy already; Smart adds isolated resources only.
- Production deployment is a separate owner-authorized step after the tag.
