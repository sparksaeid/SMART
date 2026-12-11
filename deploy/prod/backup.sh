#!/usr/bin/env bash
# Daily production backup for the isolated smart Compose stack.
set -euo pipefail

BACKUP_DIR=/home/smart/backups
RETENTION_DAYS=7
IMAGE=smart-api:v1.0.0
STAMP=$(date -u +%Y%m%dT%H%M%SZ)

install -d -m 700 "$BACKUP_DIR"
DUMP="$BACKUP_DIR/smart-$STAMP.dump"
DATA="$BACKUP_DIR/data-$STAMP.tar.gz"

docker exec smart-db-1 pg_dump -U smart -d smart --format=custom > "$DUMP.tmp"
mv "$DUMP.tmp" "$DUMP"
docker run --rm -v smart_smart-data:/data:ro -v "$BACKUP_DIR":/backup "$IMAGE" \
  tar -czf "/backup/data-$STAMP.tar.gz" -C /data .
chmod 600 "$DUMP" "$DATA"

find "$BACKUP_DIR" -maxdepth 1 -type f -name 'smart-*.dump' -mtime "+$RETENTION_DAYS" -delete
find "$BACKUP_DIR" -maxdepth 1 -type f -name 'data-*.tar.gz' -mtime "+$RETENTION_DAYS" -delete

echo "backup complete: $BACKUP_DIR ($STAMP)"
