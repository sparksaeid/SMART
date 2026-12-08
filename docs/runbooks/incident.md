# Incident Runbook

The shared VPS also runs the live `signal-trader` stack. Never restart, stop, prune or edit its
containers, volumes, `/home/signal`, Caddy block, systemd units or Wine/MT5 processes. Smart actions
must be isolated to Compose project `smart` (or `smart-staging`).

## Severity

- **SEV-1**: live orders or credentials exposed, data loss, trading uncontrolled. Stop trading
  first, then investigate.
- **SEV-2**: API down, logins failing, backtests/paper stuck, news or data stale.
- **SEV-3**: degraded UI, one account/terminal, non-critical job retry.

## First 10 minutes

1. Preserve evidence: note the UTC time, release/image digest, request ids and the failing screen.
2. Stop the bleeding with product controls, not a host restart:
   - global STOP ALL or maintenance mode in admin;
   - pause/stop the affected instance;
   - emergency stop (hold to confirm) for a live instance;
   - turn off the live flag if the failure is live-only.
3. Check whether the failure is Smart-only. Never touch `signal-trader` to "free resources".
4. Open an incident note with severity, owner, impact and the last known good digest.

## Read-only diagnostics (Smart only)

```bash
ssh smart-agent
docker compose -p smart -f /home/smart/app/compose.yml ps
docker compose -p smart -f /home/smart/app/compose.yml logs --since 15m --tail 200 api
docker compose -p smart -f /home/smart/app/compose.yml logs --since 15m --tail 200 worker
curl -fsS http://127.0.0.1:8081/healthz
curl -fsS http://127.0.0.1:8081/readyz
docker exec smart-postgres pg_isready -U smart -d smart
docker exec smart-redis redis-cli ping
```

Admin dashboard: component health, worker heartbeat, queue depth, backtest failure rate, news/data
health and instance states. Admin log search is bounded; use request ids from user reports.

## Recovery

- **Bad release**: roll back images with [rollback](rollback.md).
- **Bad migration**: restore the pre-deploy dump with [backup and restore](backup-restore.md).
- **Credential/key issue**: follow [key rotation](key-rotation.md); keep old keys readable.
- **Stuck job**: cancel the run in the UI/API, then let arq retry. Do not delete queue keys blindly.
- **Terminal loss**: mark the terminal disconnected, keep broker SL/TP, restart only that isolated
  terminal container/prefix; do not restart the host.
- **Redis loss**: API should degrade to fail-open maintenance/health and WebSockets reconnect; jobs
  resume from queued state. Verify with the reliability drill.
- **Caddy/TLS**: validate the Smart block and reload Caddy only with owner approval.

## Communication

- Tell affected users in plain language through the bot broadcast; never include credentials,
  internal hosts or stack traces.
- Update the owner at the severity cadence; for SEV-1, immediately.
- Close with a blameless postmortem: timeline, root cause, detection gap, data impact, follow-up
  tasks with owners and dates.

## Verification after recovery

- `/healthz`, `/readyz`, worker heartbeat and admin components green.
- One login, one account snapshot, one backtest, one paper start/stop and a live-gate read.
- No duplicate orders or trades in reconciliation.
- The incident record contains commands executed, evidence paths and the final digest.
