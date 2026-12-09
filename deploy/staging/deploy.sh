#!/usr/bin/env bash
# Isolated staging deploy/update. Run on the VPS as the smart-agent user.
set -euo pipefail

ROOT="${SMART_STAGING_ROOT:-/home/smart/staging}"
APP="${ROOT}/app"
ENV_FILE="${ROOT}/staging.env"
COMPOSE="${APP}/deploy/compose.staging.yml"

test -f "$ENV_FILE" || {
  echo "missing $ENV_FILE; copy deploy/staging.env.example and fill it" >&2
  exit 1
}
test -f "$COMPOSE" || {
  echo "missing $COMPOSE" >&2
  exit 1
}

ln -sfn "$ENV_FILE" "$APP/deploy/staging.env"

cd "$APP"
docker compose --env-file "$ENV_FILE" -f "$COMPOSE" build
docker compose --env-file "$ENV_FILE" -f "$COMPOSE" run --rm api alembic upgrade head
docker compose --env-file "$ENV_FILE" -f "$COMPOSE" up -d
docker compose --env-file "$ENV_FILE" -f "$COMPOSE" ps

for attempt in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:8081/healthz >/dev/null; then
    curl -fsS http://127.0.0.1:8081/healthz
    curl -fsS http://127.0.0.1:8081/readyz
    exit 0
  fi
  sleep 2
done
echo "staging API did not become healthy" >&2
exit 1
