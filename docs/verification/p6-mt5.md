# Phase 6 verification - MT5 spike and read-only adapter

## T-006-01 - Wine/MT5 spike and bridge ADR

Status: done 2026-12-07
Files: `docs/adr/0006-mt5-bridge-spike.md`, `docs/verification/mt5-spike.md`.

Evidence:

| Check | Result |
|-------|--------|
| Login with the Aron demo | connected on the first clean attempt; build 6308; masked login `****3817` |
| Account info / positions / history | returned; flat account, no deals in the previous 7 days |
| M1 rates | 10 bars; latest 2026-12-07T08:34Z |
| Symbol specs | `EURUSD.` digits 5, contract 100000, min 0.01, max 10, step 0.01, FOK |
| Demo order round-trip | buy 0.01 at 1.08299, close both retcode `10009` |
| Isolation | `/opt/smart-spike` prefix, netns `smartspike`, Xvfb `:97`; `signal-trader` untouched |
| Cleanup | prefix, netns, veth/iptables, Xvfb and credentials removed; PIDs 594181/594304 still running |

Findings that shape the adapter work:

- The bridge is the official Python `MetaTrader5` package in a Windows Python 3.11 under Wine.
- MT5 binds a fixed IPC port `127.0.0.1:22346`, so each account terminal needs its own network
  namespace (or host) in addition to its own `WINEPREFIX`.
- AutoTrading is off by default (`10027`); the supervisor must enable it for trade access.
- The broker symbol carries a trailing dot (`EURUSD.`); the registry mapping must resolve it.
- Filling mode is FOK (`1`); IOC is rejected with `10030`.
- One terminal costs ~193 MB RSS and ~8% CPU after startup, plus ~60 MB for the Python bridge.
  The current 3.9 GB VPS shared with `signal-trader` supports 2-3 terminals, not the default 20.
- PR #78 (`https://github.com/sparksaeid/SMART/pull/78`) had green CI run `47765403289` and was
  merged on 2026-12-07 (merge commit `5538a37`).

## T-006-05 - MT5 read-only adapter

Status: done 2026-12-07
Files: `packages/brokers/src/smart_brokers/mt5/{client,gateway,mapping}.py`,
`tests/unit/brokers/test_mt5_mapping.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/unit/brokers/test_mt5_mapping.py -q` | **8 passed** |
| `uv run pytest -m "not slow"` with local Postgres + Redis | **299 passed, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (249 source files) |

Behavior notes:

- `Mt5Client` is the bridge contract (initialize, account, positions, history, symbol info/tick,
  select, shutdown). `Mt5ModuleClient` wraps the vendor module; `load_mt5_client` imports it
  lazily and fails with `BrokerError` outside the Wine bridge. Credentials hide the password from
  `repr`; no credential is logged.
- Mapping covers account balance/equity/margin/leverage, open positions (zero SL/TP becomes
  `None`), deals (entry in/out/inout, smart magic vs manual vs unknown source), symbol specs
  (margin rate from `margin_initial`/price or leverage) and ticks (ms timestamp, zero quote
  rejected).
- The gateway resolves canonical `EURUSD` to broker `EURUSD.` through `SymbolRegistry`, maps
  broker symbols back to canonical, and exposes only the monitor surface.
- Every blocking vendor call runs in a thread under `asyncio.wait_for`; a timeout raises
  `BrokerTimeout`. A failed initialize maps to `AuthError`, `BrokerTimeout` or `Disconnected`
  from the vendor code; a `None` account/positions/history raises `Disconnected`; unknown symbols
  raise `UnknownSymbol`.
- `shortcut:` the in-process client is the adapter half of the bridge. The private Wine RPC
  transport that lets the Linux worker use it is split into T-006-06a, so this task stays at the
  mapping/adapter contract.

## T-006-06a - Private Wine bridge transport

Status: done 2026-12-07
Files: `packages/brokers/src/smart_brokers/mt5/bridge.py`,
`apps/worker/src/smart_worker/terminals/bridge.py`,
`tests/integration/test_bridge_transport.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/integration/test_bridge_transport.py -q` | **9 passed** |
| `uv run pytest -m "not slow"` with local Postgres + Redis | **308 passed, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (253 source files) |

Behavior notes:

- The server runs in the Wine Python beside MT5 and speaks one JSON object per line. It handles
  initialize, last error, account, positions, history, symbol info/tick, select and shutdown;
  vendor namedtuples are converted to JSON objects, and unknown methods return a protocol error.
- The worker-side `BridgeMt5Client` implements `Mt5Client` and turns JSON objects back into
  attribute objects, so the existing mapping/gateway code is unchanged. The socket channel is
  serialized with a lock, maps a read timeout to `BrokerTimeout`, an empty/closed socket to
  `Disconnected`, and bridge error payloads to the matching broker error.
- Credentials travel only in the initialize request over the private channel; the server never
  logs requests, scrubs the password from error messages, and the worker passes no credential in
  argv. The server binds loopback by default and is intended to live in the terminal network
  namespace (T-006-06).
- `shortcut:` the transport has no authentication beyond the isolated loopback namespace; the
  supervisor must keep the bridge port private and one bridge per account.

## T-006-06 - TerminalSupervisor and capacity guard

Status: done 2026-12-07
Files: `apps/worker/src/smart_worker/terminals/{types,launcher,supervisor}.py`,
`tests/integration/test_terminal_supervisor.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/integration/test_terminal_supervisor.py -q` | **8 passed** |
| `uv run pytest -m "not slow"` with local Postgres + Redis | **316 passed, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (257 source files) |

Behavior notes:

- The supervisor keeps one record per account, starts idempotently, and refuses a new terminal
  with a friendly `CapacityError` when `max_active` (default 3) is reached. The utilization
  snapshot reports active/capacity/available plus each account's state, pid, restarts, last error,
  last use and next restart.
- `health_check` treats a dead process as `ERROR`; the first crash restarts immediately, then
  exponential backoff grows from 5 s to a 5 min cap. A failed restart keeps the error and retries
  after the backoff; `restart` is available for an explicit admin action.
- `stop_idle` stops running terminals idle for 30 minutes by default; `touch` records activity.
  `shutdown` stops every terminal. Stop is terminate -> wait -> kill and is best-effort.
- `SubprocessLauncher` takes a command builder, merges environment variables and never uses a
  shell. `wine_bridge_command` builds the Wine/netns bridge command; the production command
  builder still owns starting Xvfb/MT5 around it (deployment wiring, not supervisor logic).
- `shortcut:` the supervisor is in-memory and does not persist state; the worker will sync
  `terminals` rows when the API wiring lands.

## T-006-14 - Monitor read-only enforcement

Status: done 2026-12-07
Files: `packages/brokers/src/smart_brokers/gateway.py`,
`tests/security/test_read_only.py`.

Evidence:

| Check | Result |
|-------|--------|
| `uv run pytest tests/security/test_read_only.py -q` | **5 passed** |
| `uv run pytest -m "not slow"` with local Postgres + Redis | **342 passed, 1 deselected** |
| `uv run ruff check .` / `ruff format --check .` / `uv run mypy .` | pass (276 source files) |

Behavior notes:

- `MonitorGateway`, `Mt5MonitorGateway` and `SimulatedGateway` have none of `place_order`,
  `modify_position` or `close_position` in their public surface; the test asserts the disjoint set
  and that `getattr` raises `AttributeError`. `TradeGateway`/`SimulatedTradeGateway` do expose all
  three.
- `require_trade_access` is the runtime guard: it returns a `TradeGateway` unchanged, or raises
  typed `ReadOnlyViolation` and calls the supplied audit callback for a monitor gateway. The test
  records `read_only_violation`.
- This is enforcement by construction plus a guard, not a monitor class that silently implements
  trade methods and refuses at call time. The API audit sink will pass the callback when a
  trade-capable service is wired in P13.
