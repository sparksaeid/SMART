#!/usr/bin/env bash
# Smart-only MT5 terminal + Wine bridge. Runs inside the smartmt5 network namespace.
set -euo pipefail

export DISPLAY=:98
export WINEPREFIX=/home/smart/mt5/prefix
export WINEDEBUG=-all
export WINEDLLOVERRIDES='mscoree,mshtml='
export SMART_BRIDGE_HOST=0.0.0.0
export SMART_BRIDGE_PORT=22347

cd "$WINEPREFIX"

TERM_PID=""
# Reuse a terminal that is already listening; start one only when its IPC port is absent.
if ! ss -ltn | grep -q '127.0.0.1:22346'; then
  /usr/bin/wine 'C:\Program Files\MetaTrader 5\terminal64.exe' /portable &
  TERM_PID=$!
  for _ in $(seq 1 30); do
    ss -ltn | grep -q '127.0.0.1:22346' && break
    sleep 2
  done
fi

/usr/bin/wine 'C:\Python311\python.exe' -u 'Z:\home\smart\mt5\bridge\bridge.py' &
BRIDGE_PID=$!

cleanup() {
  kill "$BRIDGE_PID" 2>/dev/null || true
  if [ -n "$TERM_PID" ]; then
    kill "$TERM_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT

# If either the terminal or the bridge exits, stop the service so systemd restarts both.
if [ -n "$TERM_PID" ]; then
  wait -n "$TERM_PID" "$BRIDGE_PID" || true
else
  wait "$BRIDGE_PID" || true
fi
exit 1
