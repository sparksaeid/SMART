# Rollback Runbook

Rollback is a controlled release action, not an emergency guess. Decide the failing layer first:
application code, database schema, strategy version or credentials.

## Application rollback (no schema change)

Use the previous image digests recorded at deploy time:

```bash
ssh smart-agent
cd /home/smart/app
SMART_IMAGE_TAG=<previous-sha> docker compose -p smart -f compose.yml up -d --no-deps api bot worker web
curl -fsS http://127.0.0.1:8081/healthz
curl -fsS http://127.0.0.1:8081/readyz
```

If the bad change is a merge on `main`, revert it and tag a new patch release; never move the
`v1.0.0` tag.

## Database migration rollback

Only when the previous image is incompatible with the new schema and a backup is not preferable:

```powershell
uv run alembic -c alembic.ini downgrade -1
uv run alembic -c alembic.ini current
```

The reliability drill proves disposable upgrade -> downgrade -> upgrade and restores the head:

```powershell
uv run python scripts/drills/reliability.py
```

For production, take a fresh dump first and run the downgrade on a disposable copy; if it fails,
restore the pre-deploy dump with [backup and restore](backup-restore.md) instead of forcing it.

## Strategy version rollback

Use the instance version screen or API rollback, which restores the previous version and parameter
snapshot atomically and writes an audit row. The previous version stays in history. Do not edit a
published version in place; publish a new patch instead.

## Credential key rollback

Never delete an old credential key until the re-wrap is verified. If rotation fails, restore the
previous `CREDENTIAL_KEY_ID`/`CREDENTIAL_MASTER_KEY`, keep the failed key in
`CREDENTIAL_PREVIOUS_KEYS`, restart and re-run the dry-run in
[key rotation](key-rotation.md). Restore from backup only if envelopes are unreadable.

## Verification

- `/healthz`, `/readyz`, admin component health and one smoke backtest.
- A paper start/stop and an account snapshot.
- The previous image digest and the rollback timestamp in the incident/release record.
- Do not restart, stop or prune `signal-trader` at any point.
