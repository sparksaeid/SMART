#!/usr/bin/env bash
# Nightly PostgreSQL dump + candle/data snapshot with optional off-server copy.
set -euo pipefail

: "${SMART_DATABASE_URL:?SMART_DATABASE_URL is required}"
BACKUP_DIR="${SMART_BACKUP_DIR:-/var/backups/smart}"
DATA_DIR="${SMART_DATA_DIR:-./data}"
RETENTION_DAYS="${SMART_BACKUP_RETENTION_DAYS:-7}"
REMOTE="${SMART_BACKUP_REMOTE:-}"

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DATABASE_URL="${SMART_DATABASE_URL/+asyncpg/}"
mkdir -p "$BACKUP_DIR"

pg_dump --format=custom --file="$BACKUP_DIR/smart-$STAMP.dump" "$DATABASE_URL"

if [ -d "$DATA_DIR" ]; then
  tar -czf "$BACKUP_DIR/data-$STAMP.tar.gz" -C "$DATA_DIR" .
else
  tar -czf "$BACKUP_DIR/data-$STAMP.tar.gz" -T /dev/null
fi

find "$BACKUP_DIR" -maxdepth 1 -type f -name 'smart-*.dump' -mtime "+$RETENTION_DAYS" -delete
find "$BACKUP_DIR" -maxdepth 1 -type f -name 'data-*.tar.gz' -mtime "+$RETENTION_DAYS" -delete

if [ -n "$REMOTE" ]; then
  rclone copy "$BACKUP_DIR" "$REMOTE" --include 'smart-*.dump' --include 'data-*.tar.gz'
fi

echo "backup complete: $BACKUP_DIR (stamp $STAMP)"
