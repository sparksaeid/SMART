# Implementation Plan: Accounts and Monitoring

**Feature**: `006-accounts-monitor`
**Status**: Planned
**Constitution**: principles III, IV, V, VII

## Spike first (T-006-01 gate)

Do not build the adapter before the spike proves the chain on the VPS:

1. Install a pinned Wine/MT5 in an isolated prefix/container; create a demo login.
2. Candidate A: Windows Python + official `MetaTrader5` inside Wine, exposed via RPC
   (mt5linux/rpyc style). Candidate B: an EA talking ZeroMQ/sockets. Measure both only if A fails.
3. Prove: login (investor), account info, positions, history, M1 rates, symbol specs, and on a
   demo trade account place + close an order.
4. Record exact versions, commands, memory/CPU per terminal, failure modes and a cleanup recipe in
   `docs/adr/0006-mt5-bridge-spike.md`. Add a second terminal to measure capacity.

The spike uses isolated paths and ports, and never restarts `signal-trader`, Caddy, Docker or
shared Wine/MT5 processes. Read-only host inspection first.

## Adapter design

```
packages/brokers/src/smart_brokers/
  gateway.py       BrokerGateway protocol, typed errors, AccessLevel
  mt5/             terminal bridge client, mapping, read-only gateway
  simulated.py     in-memory gateway for tests/paper
```

```python
class BrokerGateway(Protocol):
    async def connect(self) -> None: ...
    async def disconnect(self) -> None: ...
    async def get_account_info(self) -> AccountInfo: ...
    async def get_positions(self) -> list[BrokerPosition]: ...
    async def get_history(self, start: datetime, end: datetime) -> list[BrokerDeal]: ...
    async def get_symbol_spec(self, symbol: str) -> SymbolSpec: ...
    def stream_quotes(self, symbols: list[str]) -> AsyncIterator[Quote]: ...
    # Trade methods exist only on TradeGateway; MonitorGateway does not implement them.
```

Errors: `AuthError`, `TimeoutError`, `Rejected`, `Disconnected`, `ReadOnlyViolation`. Every call
has a timeout; reconnect uses exponential backoff with jitter; a circuit breaker opens after
repeated failures.

## TerminalSupervisor

- Registry row per terminal: account id, host id, prefix path, state, pid/container id, last
  health, resource usage.
- Start on demand; stop on account delete/idle; restart with backoff; max attempts then alert.
- Health: logged in, last tick age, last successful read; failures are typed and audited.
- Capacity: `MAX_ACTIVE_TERMINALS`; queue or refuse; admin utilization view.
- Logs: per-terminal, scrubbed, rotated; never include credentials.

## Credentials

- `smart_core.crypto`: AES-256-GCM, per-record data key, KEK from env/secret file, key id.
- Store `ciphertext`, `nonce`, `key_id`, `version`; no plaintext column.
- Decrypt only in the terminal supervisor process, write a 0600 temp file for the bridge, delete
  after login; never pass via argv or environment visible to other users.
- Rotation procedure documented in P11; old key ids remain decryptable during rotation.

## API

- `POST /accounts` -> validate + encrypt + create; returns masked account.
- `GET /accounts`, `GET /accounts/{id}` -> status, balances, last sync (never credentials).
- `DELETE /accounts/{id}` -> stop terminal, wipe ciphertext, audit.
- `POST /accounts/{id}/validate` -> probe without saving (rate-limited).
- `GET /accounts/{id}/positions|history|stats`, `GET /history/export.csv`.
- WebSocket `account:{id}` -> account/positions/equity updates; auth + tenant check.
- Idempotency on create; a per-account sync lock prevents duplicate terminals.

## UI

- Accounts list with status dot, add wizard (broker -> credentials -> verify), detail and delete.
- Positions: Open/History tabs, filter sheet, swipe to detail, CSV export, animated P/L.
- Position detail: mini chart with entry/exit markers, SL/TP lines, timeline.
- Account stats: KPI grid, equity curve, calendar heatmap, win/loss distribution.
- All states: loading skeleton, empty, error, offline, reduced motion; fa/en RTL.

## Testing

- Contract tests for `BrokerGateway` against `SimulatedGateway` and a recorded MT5 fixture.
- Unit: encryption/decryption, key ids, masked output, symbol mapping, stats math.
- Integration: add/validate/delete account, terminal start/stop, WS updates, IDOR.
- Security: no plaintext credentials in DB/logs/errors; monitor gateway has no trade methods.
- Spike acceptance recorded; capacity numbers drive the default config.
- No test opens a real terminal or broker connection; a manual spike checklist covers the real
  path once.

## Risks

- Wine/MT5 instability: supervisor + health checks + isolated prefixes; never share a prefix.
- Multiple logins from one IP: broker policy risk (Q2); measure and document.
- Credential leakage: tmpfile permissions, scrubber, no argv; security tests.
- VPS contention: measure alongside `signal-trader`; cap terminals; do not oversubscribe.
