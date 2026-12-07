# ADR 0006 - MT5 bridge for v1: Python MetaTrader5 package under Wine

- Status: Accepted (spike completed 2026-12-07)
- Deciders: owner, engineering
- Context: P6 needs a proven Wine/MT5 chain before any adapter code (T-006-01). The VPS also runs
  the live `signal-trader` stack and must stay untouched.

## Decision

Use the official Python `MetaTrader5` package running in a Windows Python 3.11 interpreter under
Wine, one MT5 terminal per broker account, as the v1 bridge. A terminal supervisor owns each
terminal's lifecycle, and the API/worker talk to the supervisor rather than driving Wine directly.

Each account terminal must run with:
- its own `WINEPREFIX` and portable MT5 data directory,
- its own network namespace (or an isolated host) because MT5's IPC port `127.0.0.1:22346` is
  fixed and collides with another terminal on the same loopback,
- AutoTrading enabled deliberately when the account has trade access (the Python API returns
  `10027 AutoTrading disabled by client` until the terminal's Algo Trading control is on),
- the broker's exact symbol names from the server (Aron exposes `EURUSD.` with a trailing dot).

Monitor mode still uses investor credentials and a gateway surface with no trade methods. Live
mode additionally needs the release flag, trade credentials and consent.

## Alternatives considered

- **EA/socket bridge**: rejected for v1. It needs a custom MQL5 EA, file/socket protocol and
  compiler/version handling; the Python package already gives account/positions/history/rates and
  demo order control with a smaller surface.
- **MetaAPI**: excluded by the owner for 1.0.0.
- **One shared terminal for all accounts**: rejected; credentials, isolation and MT5's single IPC
  port make it unsafe.

## Spike evidence

The isolated spike (T-006-01) proved login, account info, positions, history, M1 rates, symbol
specs and a demo market order round-trip against `AronMarkets-Demo` (MT5 build 6308, Wine 11.23).
Details and resource measurements are in `docs/verification/mt5-spike.md`.

Measured on the current VPS (2 vCPU, 3.9 GB RAM, alongside `signal-trader`):
- terminal RSS ~193 MB, Python bridge ~60 MB;
- terminal CPU settled from ~41% at startup to ~8% after 60 s with charts open;
- ~2.3 GB RAM still available with one spike terminal and Python running.

Capacity consequence: the default `MAX_ACTIVE_TERMINALS=20` is not safe on this VPS. v1 should cap
at 2-3 terminals or move terminals to a larger host; the admin utilization view must show the
measured cost. This is a configuration decision for T-006-06/T-006-09, not a blocker for the
adapter port.

## Cleanup

The spike used `/opt/smart-spike` with a copied clean template, removed saved account/config and
the signal-trader code directory, and a dedicated network namespace. It was deleted after the
spike, together with the namespace, veth/iptables rules, Xvfb display and credentials. The
`signal-trader` processes and port `22346` were verified unchanged; no stack files were edited.

## Consequences

- The supervisor must create/own a Wine prefix and netns per account; this becomes part of the
  terminal runtime contract.
- The broker symbol registry needs a suffix mapping (`EURUSD` -> `EURUSD.` for Aron) and the
  monitor gateway must expose only read methods.
- AutoTrading is a supervised state, not an assumption; the UI/API must surface a terminal that
  cannot trade because Algo Trading is off.
- The PyPI `MetaTrader5` extension deadlocks under Wine in its 12-byte `ReadFile` handshake. The
  bridge applies the vendored MIT `wine-mt5-ipc-patch` before importing the extension; mapping also
  normalizes the broker server clock (Aron demo was +2h) to UTC and uses `trade_contract_size`.
