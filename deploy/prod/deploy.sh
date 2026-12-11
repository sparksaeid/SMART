#!/usr/bin/env bash
# Production deploy/update on the VPS. Run as root after the release tag and owner approval.
set -euo pipefail

ROOT=/home/smart/app
ENV_FILE="${ROOT}/.env"
COMPOSE="${ROOT}/deploy/compose.yml"
PROJECT=smart

test -f "$ENV_FILE" || {
  echo "missing $ENV_FILE; copy deploy/prod.env.example and fill it" >&2
  exit 1
}
test -f "$COMPOSE" || {
  echo "missing $COMPOSE" >&2
  exit 1
}

ln -sfn "$ENV_FILE" "${ROOT}/deploy/.env"
cd "$ROOT"

docker compose -p "$PROJECT" --env-file "$ENV_FILE" -f "$COMPOSE" build
docker compose -p "$PROJECT" --env-file "$ENV_FILE" -f "$COMPOSE" run --rm api alembic upgrade head
docker compose -p "$PROJECT" --env-file "$ENV_FILE" -f "$COMPOSE" up -d
docker compose -p "$PROJECT" --env-file "$ENV_FILE" -f "$COMPOSE" ps

for _ in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:8083/healthz >/dev/null; then
    curl -fsS http://127.0.0.1:8083/healthz
    curl -fsS http://127.0.0.1:8083/readyz
    exit 0
  fi
  sleep 2
done
echo "production API did not become healthy" >&2
exit 1
