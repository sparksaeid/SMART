# Tasks: DevOps and Operations

**Feature**: `cross-cutting/devops`
**Status**: Planned
**Rule**: no deploy before `v1.0.0`; all VPS changes are additive and isolated.

### T-OPS-01 - Add Dockerfiles and `.dockerignore`
- **Goal**: Multi-stage uv builds for api/bot/worker, non-root, healthcheck and pinned base.
- **Files**: `docker/Dockerfile.api`, `docker/Dockerfile.bot`, `docker/Dockerfile.worker`, `.dockerignore`.
- **Acceptance**: images build from a clean cache; run non-root; no secrets in layers.
- **Test**: `docker build` + container smoke
- **Requirements**: NFR-011, SEC-009
- **Depends**: T-001-01

### T-OPS-02 - Write the production Compose and Caddy config
- **Goal**: `name: smart`, isolated network/volumes/ports, Caddy site block and headers.
- **Files**: `deploy/compose.yml`, `deploy/Caddyfile`, `deploy/.env.example`.
- **Acceptance**: `docker compose config` shows no shared names/ports; Caddy validates.
- **Test**: `docker compose config`, `caddy validate`
- **Requirements**: NFR-011, NFR-001
- **Depends**: T-OPS-01

### T-OPS-03 - Add health, readiness and metrics endpoints
- **Goal**: `/healthz`, `/readyz` (DB/Redis/queue) and `/metrics` with core counters.
- **Files**: `apps/api/src/smart_api/health.py`, `packages/core/src/smart_core/metrics.py`.
- **Acceptance**: readiness fails when a dependency is down; metrics expose queue/terminal/error.
- **Test**: `tests/integration/test_health.py`
- **Requirements**: NFR-004, NFR-001
- **Depends**: T-001-01

### T-OPS-04 - Add structured logging and request ids
- **Goal**: JSON logs, request id propagation, redaction and no secret fields.
- **Files**: `packages/core/src/smart_core/logging.py`, `apps/api/src/smart_api/middleware/request_id.py`.
- **Acceptance**: every request/worker log has an id; scrubber tests pass.
- **Test**: `tests/unit/test_logging.py`
- **Requirements**: NFR-004, SEC-003
- **Depends**: T-SEC-03

### T-OPS-05 - Add the migration/deploy pipeline
- **Goal**: Automated migrations, readiness gate, traffic switch and artifact digest recording.
- **Files**: `deploy/scripts/deploy.ps1`, `.github/workflows/release.yml`.
- **Acceptance**: a failed migration stops the deploy; the digest/version are recorded.
- **Test**: dry run on a disposable environment
- **Requirements**: NFR-011, NFR-008
- **Depends**: T-OPS-02

### T-OPS-06 - Add rollback and the runbook
- **Goal**: One-command rollback (image + migration policy) and a tested runbook.
- **Files**: `deploy/scripts/rollback.ps1`, `docs/runbooks/rollback.md`.
- **Acceptance**: rollback restores health and the previous version; commands are exact.
- **Test**: rollback drill (P11)
- **Requirements**: NFR-011, NFR-008
- **Depends**: T-OPS-05

### T-OPS-07 - Add backups and restore
- **Goal**: Nightly pg_dump + candle snapshot, off-server target and restore script.
- **Files**: `deploy/backup/*`, `docs/runbooks/backup-restore.md`.
- **Acceptance**: restore into a disposable DB passes health + sample backtest; RTO recorded.
- **Test**: restore drill
- **Requirements**: NFR-001, NFR-008
- **Depends**: T-OPS-02

### T-OPS-08 - Add CI image build and container smoke
- **Goal**: Build images in CI, scan, run a container smoke against Postgres/Redis.
- **Files**: `.github/workflows/ci.yml`, `scripts/container_smoke.sh`.
- **Acceptance**: image smoke passes; digest uploaded; a failure blocks merge.
- **Test**: CI job
- **Requirements**: NFR-011, SEC-009
- **Depends**: T-OPS-01, T-TEST-06

### T-OPS-09 - Add dependency and image scanning
- **Goal**: pip-audit/npm audit, image scan, pinned digests and accepted-risk register.
- **Files**: `.github/workflows/ci.yml`, `docs/security/accepted-risks.md`.
- **Acceptance**: scans run; a high finding fails unless an owner/expiry entry exists.
- **Test**: CI audit job
- **Requirements**: SEC-009
- **Depends**: T-OPS-01

### T-OPS-10 - Run the VPS isolation and deploy dry run
- **Goal**: Validate names/ports/Caddy isolation and a staging dry run without touching the other
  product; record evidence.
- **Files**: `docs/verification/vps-isolation.md`, `deploy/scripts/preflight.ps1`.
- **Acceptance**: preflight proves separate project/ports/volumes/site; no shared restart; owner
  approval recorded before any deploy.
- **Test**: preflight script + staging dry run
- **Requirements**: NFR-011, NFR-001
- **Depends**: T-OPS-02, T-OPS-05
