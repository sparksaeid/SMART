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

# Reuse a terminal that is already listening; start one only when its IPC port is absent.
if ! ss -ltn | grep -q '127.0.0.1:22346'; then
  /usr/bin/wine 'C:\Program Files\MetaTrader 5\terminal64.exe' /portable &
  for _ in $(seq 1 30); do
    ss -ltn | grep -q '127.0.0.1:22346' && break
    sleep 2
  done
fi

exec /usr/bin/wine 'C:\Python311\python.exe' -u 'Z:\home\smart\mt5\bridge\bridge.py'
