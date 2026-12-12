# Production Deployment - Smart 1.0.0

**Date**: 2026-12-11
**Patch**: production now runs `1.0.1` for the Telegram login fix; see
[production-1.0.1](production-1.0.1.md).
**Release tag**: `v1.0.0` on `1738054`
**Deploy commit**: `4193edc` (only `deploy/` and the deploy runbook changed after the tag; the
runtime code is identical to `v1.0.0`)
**Owner**: Telegram `6053717657` (admin)
**Domain**: `https://smarttraderbot.duckdns.org`
**Verdict**: deployed and smoke-tested; live trading remains P13/disabled.

## Stack

- Directory `/home/smart/app`; Compose project `smart`; own `smart-db`, `smart-redis` and
  `smart-data` volumes.
- Images `smart-api:v1.0.0`, `smart-worker:v1.0.0`, `smart-bot:v1.0.0`, `smart-web:v1.0.0`.
- Web is bound to `127.0.0.1:8083`; db/redis/api/worker/bot have no host ports. The host Caddy
  terminates TLS and proxies the domain to the web container, whose Caddy proxies `/api/*` to the
  API.
- Database migrated from empty to head `1fd8bd563c3c`.
- The Smart MT5 bridge/terminal (`10.200.0.2:22347`) is shared read-only for market data; no new
  terminal or signal-trader resource was used.
- Staging was stopped after the soak to free memory; its volumes and evidence remain.

## Smoke results

| Flow | Result |
|------|--------|
| HTTPS health | `/healthz` 200, `/readyz` 200, web root 200 |
| TLS | Let's Encrypt certificate obtained via HTTP-01; HTTPS valid |
| Owner auth | initData verified; user `6053717657`, role `admin`, active |
| Consent | risk disclosure accepted; settings/consent 200 |
| Admin health/flags | 200; database, Redis/queue, worker and market-data components OK |
| Strategy catalog | Smart 1.0.0 published |
| Paper | start 200 `running`, 191 equity points, stop 200 `stopped` |
| Admin re-sync | 200; 297 EURUSD M15 bars written |
| Backtest | run `01a26593-f48a-7c32-b341-ae306209a03c` reached `done` |
| Bot | `getMe` ok, menu button `Open Smart` points at the domain, test message delivered |
| UI | home, paper, settings and admin rendered; axe 0 critical/serious; RTL no overflow |
| Logs | no API 5xx, no worker traceback during the smoke |
| Backup/restore | nightly timer enabled; first dump + volume archive written; restore row counts match |

Screenshots: [home](production/home-en.png), [paper](production/paper-en.png),
[settings fa](production/settings-fa.png), [admin](production/admin-en.png).

## Safety and rollback

- `signal-trader` containers, volumes, config, Caddy block and database were not restarted or
  edited. Its block remains before the new `smarttraderbot.duckdns.org` block.
- Caddyfile backup: `/etc/caddy/Caddyfile.bak-20261211-1`; `caddy validate` passed and Caddy was
  reloaded.
- Production `.env` is mode 600 at `/home/smart/app/.env`; no secret is in git or the logs.
- The smoke JWT secret was rotated after testing, so smoke tokens are invalid.
- `/home/smart/backups` is mode 700; `smart-backup.timer` runs daily at 03:15 UTC with 7-day
  retention. The first dump and `smart_smart-data` archive are present, and a restore into
  `smart_restore_check` matched source counts for users, instances, backtests and alembic. Off-server
  replication remains pending.
- Rollback: follow `docs/runbooks/rollback.md`; stop the `smart` Compose project, restore the previous
  Caddyfile if needed, and keep the data volumes. The DB was fresh, so no production data predates
  this deploy.

## Remaining

- Add an off-server `rclone` target for the backups and verify a scheduled run.
- Monitor the production stack and the MT5 bridge; run the owner-side Telegram client/backup drill.
- Live trading and P13 acceptance remain separate and `LIVE_TRADING_ENABLED=false`.
