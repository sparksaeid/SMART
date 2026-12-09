# Smart MT5 staging terminal

The staging paper/monitor soak needs a Smart-owned MetaTrader 5 terminal. It must never share
ports, prefixes, processes or systemd units with `signal-trader`.

## Layout on the VPS

| Path | Purpose |
|------|---------|
| `/home/smart/mt5/prefix` | Smart Wine prefix (copy of the clean template, signal files removed) |
| `/home/smart/mt5/bridge/bridge.py` | JSON-lines bridge server |
| `/home/smart/mt5/bridge/wine_patch.py` | MT5 IPC patch for Wine |
| `/home/smart/mt5/run.sh` | terminal + bridge launcher |
| `/home/smart/mt5/netns-up.sh` | idempotent `smartmt5` namespace setup |

Install the units from `deploy/staging/mt5/`, then enable `smart-mt5-netns`, `smart-xvfb` and
`smart-mt5`. The bridge listens on `10.200.0.2:22347`; the host reaches it through
`veth-smart` (`10.200.0.1`). The terminal keeps its own IPC port `22346` inside the namespace.

## Verify

```bash
systemctl status smart-mt5.service --no-pager
ip netns exec smartmt5 ss -ltn | grep -E '22346|22347'
docker exec smart-staging-api-1 python -c \
  "import socket; socket.create_connection(('10.200.0.2', 22347), 5); print('bridge ok')"
```

`smart-mt5.service` restarts both the terminal and the bridge on failure. **Never** stop it with
`pkill` patterns; use `systemctl stop smart-mt5.service`, which only touches the Smart cgroup.
