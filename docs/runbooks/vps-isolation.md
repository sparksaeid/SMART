# VPS isolation runbook

Applies to `185.110.189.121` (`srv3619209691`, Ubuntu 24.04, Germany). The host runs the live
`signal-trader` product. Smart is not deployed yet and MUST NOT be deployed before release 1.0.0.

## Access

- Use the dedicated agent key: `ssh smart-agent` (key `~/.ssh/smart_agent_ed25519`).
- Shared keys (`smart-vps`, `signal_trader_ed25519`, etc.) belong to other work; do not modify or
  delete them, and do not edit their `~/.ssh/config` blocks.
- Root is key-only; password login is disabled. Never loosen SSH, UFW or sudo settings.

## What is running (observed 2026-12-04, read-only)

- Compose project `signal-trader` in `/home/signal/app`
  - `signal-trader-app-1` on `0.0.0.0:8080` (healthy)
  - `signal-trader-postgres-1` on `127.0.0.1:5432` (healthy)
- Caddy on 80/443 with the site block `signaltrader.duckdns.org`
- MT5/Wine: `/opt/wine-staging`, systemd `signal-trader-xvfb.service` and
  `signal-trader-mt5.service`, plus `wineserver` processes
- UFW allows 22/80/443; sshd is hardened.

## Hard rules

1. Never restart, stop, rebuild, prune or edit anything owned by `signal-trader`: containers,
   volumes, `/home/signal`, its `.env`, its Caddy block, its systemd units, Wine/MT5 processes.
2. Never run global destructive Docker commands (`system prune`, `volume prune`, daemon restart).
3. Smart uses a separate directory (planned `/home/smart/app`), Compose project `smart`,
   host ports starting at `8081`, its own Postgres volume and its own Caddy site block.
4. Database and Redis are not published on the host; only Caddy exposes 80/443. Any debug port is
   bound to `127.0.0.1` and temporary.
5. Adding an SSH key entry for this project is allowed; editing other entries is not.
6. Read-only inspection is allowed. Any shared-service restart (Caddy, Docker, sshd) requires
   explicit owner approval and a rollback plan.
7. Do not copy real credentials, `.env` files or databases off the host. Use synthetic data for
   tests.
8. The P6 Wine/MT5 spike must run in an isolated prefix/container with its own ports and resource
   limits. Measure RAM/CPU first; do not assume capacity.

## Planned Smart deployment (not authorized yet)

| Item | Planned value |
|------|---------------|
| Directory | `/home/smart/app` |
| Compose project | `smart` |
| API host port | `8081` (internal 8000) |
| Postgres | private volume, no host port |
| Redis | private, no host port |
| Web | static build served by Caddy |
| Caddy | separate `smarttraderbot.duckdns.org` site block; never edit the signal-trader block |
| MT5 | isolated Wine prefixes/containers, `MAX_ACTIVE_TERMINALS` measured |
| Backups | nightly `pg_dump` + candle snapshot, off-server, restore drill |

## Pre-deploy checklist (P12)

- [ ] Release `v1.0.0` tagged and all gates green.
- [ ] Owner approved deployment and provided the domain/DNS.
- [ ] New Caddy block validated with `caddy validate`; existing block untouched.
- [ ] Compose project name and ports verified with `docker compose config`.
- [ ] Secrets created on the host with mode 600; never in git or shell history.
- [ ] Database migrations run forward and back on a disposable copy.
- [ ] Health endpoints return 200; UI smoke test passes over HTTPS.
- [ ] Rollback command and backup restore tested.
