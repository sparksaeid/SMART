# ADR-0005: MT5 connectivity via a self-hosted Wine spike; no MetaApi in 1.0.0

- Status: Accepted; spike completed 2026-12-07 (bridge recorded in ADR-0006)
- Date: 2026-12-04
- Requirements: D5, SRS 13; TP-1..TP-8

## Context

Smart needs MT5 account monitoring and (gated) trading for multiple users. MetaApi is not used in
1.0.0; the owner decided on self-hosted MT5 terminals under Wine on the VPS. The broker is Aron
Groups. The exact bridge technology and per-terminal resource cost are unknown.

## Decision

Owner confirmation 2026-12-05: MetaAPI is explicitly out of 1.0.0. V1 uses the VPS and
self-hosted MT5 terminals under Wine, as decided below.

- Build a `BrokerGateway` port with typed errors and read-only/trade capability split.
- In P6, run a time-boxed spike on the VPS proving: Wine + MT5 headless login, account info,
  positions, history, M1 rates, and a demo order round-trip. Record the chosen bridge in a new ADR.
- Candidate bridges: (a) Windows Python + official `MetaTrader5` package inside Wine exposed over
  RPC (mt5linux/rpyc style); (b) an Expert Advisor over ZeroMQ/sockets. Pick the simplest reliable
  option; do not build both.
- One terminal process per connected account, isolated `WINEPREFIX`, supervised, health-checked,
  with `MAX_ACTIVE_TERMINALS` from measured RAM. Investor terminals expose read methods only.
- `SimulatedGateway` is the only adapter used by tests and paper trading.
- A `MetaApiGateway` remains a documented future stub with contract tests; no dependency now.

## Consequences

- P6 is a hard gate before accounts/monitor and live features.
- TerminalSupervisor and capacity handling are first-class, not an afterthought.
- The VPS is shared with `signal-trader`; the spike must use isolated directories, ports and
  containers and must not restart shared services. Measure first.
- Broker terms and Aron demo credentials are open questions Q2/Q13.

## Alternatives considered

- MetaApi now: violates D5 and adds cost/latency; deferred.
- MT4: out of scope.
- Direct broker REST API: Aron does not offer a supported path for this product.
