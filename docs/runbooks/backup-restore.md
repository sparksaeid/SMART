# Backup and Restore Runbook

## Nightly backup

`deploy/backup/backup.sh` writes a custom-format PostgreSQL dump and a tar.gz of the data directory
(candles, artifacts, manifests), keeps 7 days and optionally copies both to an off-server target.

```bash
SMART_DATABASE_URL=postgresql://smart:...@db:5432/smart \
SMART_BACKUP_DIR=/var/backups/smart \
SMART_DATA_DIR=/srv/smart/data \
SMART_BACKUP_RETENTION_DAYS=7 \
SMART_BACKUP_REMOTE=remote:smart-backups \
./deploy/backup/backup.sh
```

Schedule with cron (03:15 UTC):

```cron
15 3 * * * cd /srv/smart && /srv/smart/deploy/backup/backup.sh >> /var/log/smart-backup.log 2>&1
```

The remote target uses rclone; the script copies only `smart-*.dump` and `data-*.tar.gz`.

## Production timer

The isolated `smart` production stack uses `deploy/prod/backup.sh` with
`deploy/prod/smart-backup.service` and `smart-backup.timer`. It dumps `smart-db-1`, archives the
`smart_smart-data` volume, keeps 7 days and writes to `/home/smart/backups` (mode 700). Install the
timer under `/etc/systemd/system/`, enable it, and run one sample with
`systemctl start smart-backup.service`. Add an off-server `rclone` target when available.

## Restore drill

The local drill uses the Compose Postgres container (`smart-dev-postgres-1`) and proves:

```text
database: dump -> restore -> row counts match for users, strategy_instances, backtest_runs, alembic_version
candles: smart-candles-drill.tar.gz
```

Run it with `uv run python scripts/drills/restore.py` while Compose Postgres is up. It:

1. `pg_dump -Fc` the source database,
2. creates a disposable `smart_restore` database,
3. `pg_restore --no-owner` the dump,
4. compares row counts for the core tables and `alembic_version`,
5. drops the restore database and writes a tar.gz of the data directory.

## Production restore

1. Pick the newest `smart-*.dump` and `data-*.tar.gz`; verify checksums/size.
2. Create an empty database (`createdb smart_restore`) on a **separate** instance or disposable
   name; never overwrite the live database during a drill.
3. `pg_restore --no-owner --clean --if-exists -d smart_restore smart-<stamp>.dump` (omit `--clean`
   for a fresh database).
4. Extract the data snapshot to a scratch directory and point `SMART_DATA_DIR` at it.
5. Start the API with `DATABASE_URL=.../smart_restore`; check `/healthz`, `/readyz` and the admin
   health view.
6. Run one smoke backtest and compare its summary with a known-good run; confirm candles and
   manifests load.
7. Only after the drill passes, schedule the production cutover; keep the old dump and data until
   the retention window ends.

## Notes

- The local data directory is empty in this workspace, so the drill's candle archive is a valid
  empty snapshot; production restores must verify candle row counts and a smoke backtest. This is
  recorded as a T-011-10 qualification input.
- Treat dumps and data snapshots as production secrets: encrypted disk/remote bucket, restricted
  access, and the same 7-day retention unless policy says otherwise.
