# Feature Specification: Accounts and Monitoring

**Feature**: `006-accounts-monitor`
**Phase**: P6
**Status**: Planned
**Source**: SRS 8.2, 8.3, 13; FR-010..FR-015, FR-020..FR-024, TP-1..TP-8
**Input**: Connect MT5 accounts with investor access, show live positions/history/stats and prove
the self-hosted Wine/MT5 chain before building on it.

## Why

Monitoring is the first real broker value and the riskiest integration. A proven terminal chain
plus read-only enforcement lets users see their account without giving Smart trade authority.

## User stories

### US-1: Prove the terminal chain first (P0 gate)

Before product code, the team proves on the VPS that Wine + MT5 can log in with investor
credentials, read account/positions/history/M1 rates, and (on a demo with trade access) place and
close an order. The chosen bridge is recorded in an ADR.

**Independent test**: A recorded spike log shows each call and a clean shutdown; the ADR names the
bridge and measured RAM/CPU per terminal.

### US-2: Add an account safely (P1)

A user adds an Aron MT5 account with server, login and investor password; the app validates the
connection, encrypts credentials, never returns them, and shows a masked login.

**Independent test**: Wrong server/password/timeout produce friendly errors; the database contains
only ciphertext; the API never returns the password.

### US-3: See my trades (P1)

The user sees balance/equity/margin, open positions with live P/L, history with filters and CSV
export, position detail charts and account statistics.

**Independent test**: A fixture terminal stream updates positions over WebSocket < 1 s; history
filters/export match the fixture; statistics reconcile with trades.

### US-4: Disconnect cleanly (P2)

The user disconnects/deletes an account; credentials are wiped and the terminal is stopped; no
trade call is ever made in monitor mode.

**Independent test**: After deletion, the terminal is gone, the ciphertext is gone and any trade
method raises `ReadOnlyViolation`.

## Requirements

### Accounts

- **FR-010**: Users MUST add an MT5 account with broker (Aron), server, login and investor
  password (default read-only).
- **FR-011**: The connection MUST be validated before saving with friendly errors for wrong
  server, wrong password and timeout.
- **FR-012**: Credentials MUST be encrypted; the API MUST return only a masked login after save.
- **FR-013**: The account page MUST show balance, equity, margin, free margin, leverage, currency,
  connection status and last sync.
- **FR-014**: Users MUST be able to disconnect/delete an account, wiping credentials and revoking
  the provider-side connection.
- **FR-015**: The model MUST support multiple accounts; the UI MAY limit to 3 via
  `MAX_ACCOUNTS_PER_USER`.

### Monitoring

- **FR-020**: Open positions MUST show symbol, side, volume, open/current price, SL/TP, floating
  P/L and duration with live WebSocket updates and animated numbers.
- **FR-021**: History MUST support date range, symbol, side, result and source filters, infinite
  scroll and CSV export.
- **FR-022**: Position detail MUST show a mini chart with entry/exit markers, SL/TP lines and a
  timeline.
- **FR-023**: Account stats MUST include P/L today/week/month, win rate, profit factor, avg R, max
  drawdown, best/worst trade and a daily P/L calendar heatmap.
- **FR-024**: Monitor mode MUST work with investor credentials only and MUST NOT make any trading
  call; the gateway enforces this by construction.
- **SEC-002**: Credentials MUST use envelope encryption (AES-256-GCM data key wrapped by a KEK
  outside the database); plaintext exists only in the connecting process.
- **SEC-004**: Gateways are constructed with an access level; monitor gateways have no trade
  methods. Live additionally needs the flag, trade credentials and consent.
- **SEC-007**: Credential validation MUST be rate-limited and brute-force resistant.
- **TP-1**: A Wine + MT5 spike MUST run before implementation and record the chosen bridge (RPC
  vs. EA/socket) and measured resource cost in an ADR.
- **TP-2**: One terminal per connected account, isolated `WINEPREFIX`/data dir, started/stopped by
  a TerminalSupervisor.
- **TP-3**: The supervisor MUST health-check login/tick age, auto-restart with backoff, idle-stop
  monitor terminals and keep scrubbed per-terminal logs.
- **TP-4**: `MAX_ACTIVE_TERMINALS` MUST be derived from measured RAM/CPU; when full, queue/refuse
  with a friendly message and show utilization to the admin.
- **TP-5**: Credentials MUST be decrypted only at terminal start, passed via a 0600 tmpfile or
  private channel, never argv/logs, and removed after login.
- **TP-6**: Investor terminals expose only read methods; trade methods exist only for trade access.
- **TP-7**: The owner MUST confirm the broker's terms for automated VPS access (Q2).
- **TP-8**: Every gateway call MUST have timeouts, retries and a circuit breaker; a lost terminal is
  `Disconnected` and blocks new trades while broker-side SL/TP stay intact.

## Acceptance scenarios

1. **Given** the spike, **When** investor credentials log in, **Then** account info, positions,
   history and M1 rates are read and a demo order round-trip succeeds.
2. **Given** a wrong investor password, **When** the user adds the account, **Then** a friendly
   `AuthError` is shown, nothing is saved and the attempt is rate-limited/audited.
3. **Given** a saved account, **When** the API returns it, **Then** only a masked login appears and
   the database holds ciphertext + key id, never plaintext.
4. **Given** a connected monitor account, **When** the user opens Positions, **Then** open/history
   tabs, live P/L, filters, export and detail charts work in fa/en and dark/light.
5. **Given** monitor mode, **When** any trade method is invoked internally, **Then**
   `ReadOnlyViolation` is raised and audited.
6. **Given** an account deletion, **When** confirmed, **Then** the terminal stops, credentials are
   wiped and subsequent syncs stop.
7. **Given** the terminal pool is full, **When** a new account is added, **Then** the user gets a
   capacity message and the admin sees utilization.

## Success criteria

- The spike is reproducible from its ADR and uses < measured RAM/CPU per terminal.
- 100 % of credential reads/writes are ciphertext at rest; secret-scrub tests pass.
- Live position updates reach the Mini App in < 1 s locally.
- History export matches the fixture row-for-row.
- No monitor code path can call `place_order`/`modify_position`/`close_position`.

## Out of scope

Paper trading (P7), live order placement/execution service (P13), trade-password UI (P13),
MetaApi (not in 1.0.0), MT4 (never).

## Assumptions and dependencies

- The VPS is shared with `signal-trader`; the spike uses isolated directories/ports and does not
  restart shared services.
- Owner provides an Aron demo account and confirms broker terms (Q2/Q13).
- P1 auth/encryption primitives and P4 symbol mapping are accepted.
- Windows/Wine bridge choice is not assumed; the spike decides it.
