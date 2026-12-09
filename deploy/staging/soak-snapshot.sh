#!/bin/bash
# Append one staging soak sample. Runs from the smart-soak-snapshot timer.
set -euo pipefail

DB=smart-staging-db-1
LOG=/home/smart/staging/soak.log
TS=$(date -u +%Y-%m-%dT%H:%M:%SZ)
BRIDGE=$(systemctl is-active smart-mt5.service)
RESTARTS=$(systemctl show smart-mt5.service -p NRestarts --value)
WORKER=$(docker inspect -f '{{.State.StartedAt}}' smart-staging-worker-1)
HEALTH=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8081/healthz)
READY=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8081/readyz)
PORT=$(ip netns exec smartmt5 ss -ltn | grep -c ':22347' || true)
ROW=$(docker exec "$DB" psql -U smart -d smart -t -A -F '|' -c \
  "SELECT paper_status,
          coalesce(paper_state->>'last_tick_at', ''),
          coalesce(paper_state->'checkpoint'->>'last_bar_open', ''),
          (SELECT count(*) FROM equity_points WHERE instance_id = si.id),
          (SELECT count(*) FROM trades WHERE instance_id = si.id)
   FROM strategy_instances si WHERE name = 'Staging EURUSD';")
LOAD=$(cut -d' ' -f1-3 /proc/loadavg)
MEM=$(free -m | awk '/Mem:/ {print $3"/"$2"MB"}')
DISK=$(df -h / | awk 'NR==2 {print $5}')

printf '%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s\n' \
  "$TS" "$BRIDGE" "$RESTARTS" "$WORKER" "$HEALTH" "$READY" "$PORT" "$ROW" "$LOAD" "$MEM" "$DISK" \
  >> "$LOG"
