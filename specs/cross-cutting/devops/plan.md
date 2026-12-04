# Implementation Plan: DevOps and Operations

**Feature**: `cross-cutting/devops`
**Status**: Planned
**Constitution**: principles IV, VII

## Environments

| Env | Purpose | Data | Deploy |
|-----|---------|------|--------|
| local | development/tests | synthetic | Compose Postgres/Redis |
| CI | gates | ephemeral services | GitHub Actions |
| staging | soak (P11) | synthetic/demo | isolated Compose, owner-approved |
| prod | release (P12+) | real | owner-approved, after `v1.0.0` |

## Containers

- `api`, `bot`, `worker`, `web` (static build), `postgres`, `redis`; later MT5 terminal containers.
- Multi-stage Python builds (uv lock -> venv), slim base, non-root user, read-only root where
  possible, `HEALTHCHECK`, resource limits, no secrets in layers.
- Images tagged with the commit SHA + semver; the same digest is promoted. Record the digest in the
  release artifact.
- Compose: `name: smart`, internal network, only Caddy publishes 80/443; Postgres/Redis have no host
  ports; volumes named for Smart only.

## Caddy and isolation

- Separate `smart.<domain>` site block; never edit the `signal-trader` block.
- `caddy validate` before reload; reload (not restart) only after owner approval; keep a backup of
  the Caddyfile.
- Security headers, HSTS, compression, static cache, reverse proxy to `api:8000` and `web`.
- The VPS runbook (`docs/runbooks/vps-isolation.md`) is part of the deploy checklist.

## Observability

- structlog JSON -> stdout (Docker logs); request id, user id (hashed/pseudonymous where needed),
  instance/run id; no secrets.
- `/healthz` (process), `/readyz` (DB+Redis+queue), `/metrics` (Prometheus format, optional scrape).
- Metrics: request latency/count/errors, queue depth, job durations, terminal/feed health, WS
  connections, backtest cache hit rate.
- Alerts (optional in 1.0.0): readiness down, queue stuck, terminal disconnected, error rate.
- Sentry/Grafana optional and disabled by default (Q17); no PII/secrets in events.

## Backups and restore

- Nightly `pg_dump` (compressed) + candle manifest/snapshot to off-server storage; retention per
  SRS (artifacts 90 days, logs 30 days, audit 1 year).
- Restore into a disposable DB, run migrations, health and a sample backtest; record RTO/RPO.
- Secrets/KEK are backed up separately, never in the same bucket as the dump.

## Deploy and rollback

1. Pull the tagged image digest and config; run migrations (backward compatible).
2. Start new containers, wait for readiness, switch Caddy upstream, drain old.
3. Smoke test health/auth/backtest/UI; record the digest and migration version.
4. Rollback: previous image + reversible migration (or forward-fix), switch traffic, verify.
- Migrations must be backward compatible for one release (expand/contract) to allow rolling back.
- No `docker system prune`, no shared volume/network deletion, no restart of `signal-trader`.

## Testing

- `docker compose config` assertions for names/ports/volumes/no host DB ports.
- Health/readiness integration tests with a stopped dependency.
- Backup/restore and rollback drills (P11).
- CI builds the image and runs a container smoke test.
- Caddyfile validation test; site block isolation check.

## Risks

- Shared VPS contention: measure and cap; do not deploy before the tag.
- Migration rollback: expand/contract and a tested down path.
- Secret leakage in images: `.dockerignore`, build args avoided for secrets, scan.
- Caddy reload affecting the other site: validate + reload, never restart without approval.
