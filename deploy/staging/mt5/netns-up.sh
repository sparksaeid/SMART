#!/usr/bin/env bash
# Idempotent network namespace for the Smart MT5 terminal. Never touches signal-trader.
set -euo pipefail

NETNS=smartmt5
HOST_IF=veth-smart
NS_IF=veth-smart-ns
HOST_IP=10.200.0.1/24
NS_IP=10.200.0.2/24
HOST_ADDR=10.200.0.1
NS_ADDR=10.200.0.2

ip netns list | grep -q "^${NETNS}" || ip netns add "$NETNS"

if ! ip link show "$HOST_IF" >/dev/null 2>&1; then
  ip link add "$HOST_IF" type veth peer name "$NS_IF"
  ip link set "$NS_IF" netns "$NETNS"
fi

if ! ip -br addr show "$HOST_IF" | grep -q "$HOST_ADDR"; then
  ip addr add "$HOST_IP" dev "$HOST_IF"
fi
ip link set "$HOST_IF" up

if ! ip netns exec "$NETNS" ip link show "$NS_IF" >/dev/null 2>&1; then
  echo "missing $NS_IF inside $NETNS; recreate the veth pair" >&2
  exit 1
fi
if ! ip netns exec "$NETNS" ip -br addr show "$NS_IF" | grep -q "$NS_ADDR"; then
  ip netns exec "$NETNS" ip addr add "$NS_IP" dev "$NS_IF"
fi
ip netns exec "$NETNS" ip link set "$NS_IF" up
ip netns exec "$NETNS" ip link set lo up
ip netns exec "$NETNS" ip route show default | grep -q . || \
  ip netns exec "$NETNS" ip route add default via "$HOST_ADDR"

sysctl -w net.ipv4.ip_forward=1 >/dev/null
iptables -t nat -C POSTROUTING -s "$NS_ADDR/32" -o eth0 -j MASQUERADE 2>/dev/null || \
  iptables -t nat -A POSTROUTING -s "$NS_ADDR/32" -o eth0 -j MASQUERADE
iptables -C FORWARD -i "$HOST_IF" -o eth0 -j ACCEPT 2>/dev/null || \
  iptables -A FORWARD -i "$HOST_IF" -o eth0 -j ACCEPT
iptables -C FORWARD -i eth0 -o "$HOST_IF" -m state --state RELATED,ESTABLISHED -j ACCEPT 2>/dev/null || \
  iptables -A FORWARD -i eth0 -o "$HOST_IF" -m state --state RELATED,ESTABLISHED -j ACCEPT
