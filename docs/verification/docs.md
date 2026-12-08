# Docs and Runbook Verification

**Date**: 2026-12-09
**Scope**: T-011-09 documentation set and executable runbook checks.

## Documents

| Document | Path |
|----------|------|
| README / quick start | `README.md` |
| Documentation index | `docs/README.md` |
| Architecture | `docs/architecture.md` |
| API reference + OpenAPI | `docs/api.md`, `docs/api/openapi.json` |
| Strategy authoring | `docs/strategy-guide.md` |
| Design system | `docs/design/README.md` |
| FAQ (en/fa) | `docs/faq.md` |
| Runbooks | `docs/runbooks/{deploy,rollback,key-rotation,backup-restore,incident,vps-isolation}.md` |
| ADRs | `docs/adr/0001..0007` |

## Generated API reference

```powershell
uv run python scripts/generate_api_docs.py
```

Output: `docs/api/openapi.json` and `docs/api.md`, generated from the FastAPI app with 86
operations across 76 paths and 132 schemas. The script is deterministic; rerun it after any router
change.

## Link check

```powershell
uv run python scripts/check_docs_links.py
```

The checker scans every Markdown file outside generated/vendor directories, skips fenced code and
external URLs, and resolves relative paths and anchors. It runs in the CI Spec gates job.

## Runbook execution record

| Area | Commands executed | Result |
|------|-------------------|--------|
| Deploy preflight | `docker compose -f compose.yaml config --quiet`; `uv run pytest`; ruff/format/mypy; docs links; i18n | pass |
| Deploy production | `ssh smart-agent` read-only: hostname, `docker ps`, Caddy active, memory/disk | pass; no Smart deploy |
| Rollback (migration) | `uv run python scripts/drills/reliability.py` | upgrade -> downgrade -> upgrade head |
| Rollback (image) | not executed | no deployed image before v1.0.0; T-011-11 staging |
| Key rotation | `uv run python scripts/drills/key_rotation.py`; `scripts/rotate_credentials.py` dry-run/apply | 2 envelopes rewrapped |
| Backup/restore | `uv run python scripts/drills/restore.py` with local Postgres | row counts match |
| Incident diagnostics | `docker compose ps`; `logs --tail`; `pg_isready`; `redis-cli ping`; `/healthz`; `/readyz` | all healthy |
| VPS isolation | `ssh smart-agent "hostname; docker ps ..."`; `systemctl is-active caddy`; `free`; `df` | signal-trader untouched |

Production deploy/rollback/restart commands are gated by **no deployment before v1.0.0**. They are
exercised against the isolated staging environment in T-011-11; this report does not claim they
ran on production.

## Local evidence

```text
docker compose config: pass
Postgres: /var/run/postgresql:5432 - accepting connections
Redis: PONG
GET /healthz -> {"status":"ok","version":"1.0.0"}
GET /readyz  -> {"status":"ready"}
VPS: srv3619209691; caddy active; signal-trader-app-1 and signal-trader-postgres-1 only
VPS capacity: 3.9 GB RAM (2.4 GB available), 22 GB free on /
key rotation drill: 2 envelopes rewrapped to drill-new
rotation dry-run: active=dev-1; envelopes=none; rewrapped=0
rotation apply: active=dev-1; envelopes=none; rewrapped=0
restore: database dump -> restore -> row counts match
reliability: upgrade -> downgrade -1 -> upgrade head; 5 suites passed
backend: 513 passed, 2 skipped
coverage: 85% total (engine 96.3%, sessions 100%, risk 93.0%, news 94.6%)
frontend: 138 passed, 43 E2E
i18n: 1,196 keys
docs links: ok
```

## Remaining release gates

- Real staging deploy and rollback: T-011-11.
- Production Caddy block, secrets and deploy: P12 after the `v1.0.0` tag and owner approval.
- External native-speaker copy sign-off is not claimed; the agent review is in
  `docs/verification/design-review.md`.
