# Architecture

Status: implemented through P10, hardening in P11; release 1.0.0 is not deployed. The SRS is
authoritative; this document explains the system shape and the boundaries every change must keep.

## System context

```
Telegram Bot (aiogram) ─┐
Telegram Mini App (React) ─► API (FastAPI: REST /api/v1 + WebSocket /api/v1/ws)
                              │
        ┌─────────────────────┼──────────────────────┐
        ▼                     ▼                      ▼
   PostgreSQL            Redis                 Files / Parquet
   users, accounts,      queues, pub/sub,      candles, backtest
   runs, trades, audit   locks, rate limits     artifacts, manifests
        ▲                     ▲
        └──── arq workers: backtest, paper/live runner, news sync, data sync, health
                              │
                    Strategy Engine (pure Python)
                              │
    BrokerGateway (MT5 terminal / simulated)   MarketDataProvider   NewsProvider
```

## Principles

- **Modular monolith:** one repository and deployment with explicit package boundaries.
- **Ports and adapters:** the engine and services depend on interfaces, not MT5, Telegram, HTTP or
  the database.
- **One execution path:** backtest, paper and live share strategy, risk, session, news and cost
  logic. Only the clock, market data source and execution adapter differ.
- **Async I/O:** FastAPI, SQLAlchemy async, arq and HTTP clients are async; the engine is
  synchronous and deterministic.
- **Fail closed:** live access requires paper eligibility, checklist acknowledgement and a running
  Risk Guard. Platform flags and ceilings are enforced in the API and worker.

## Package boundaries

| Package | Responsibility | May import |
|---------|----------------|------------|
| `packages/core` | config, logging, crypto, shared types, errors, DB mixins | stdlib, Pydantic, SQLAlchemy |
| `packages/engine` | clock, indicators, execution, fill/cost model, portfolio, stats | `strategy_sdk`, `core` |
| `packages/strategy_sdk` | `Strategy`, `Context`, `Intent`, params schema helpers | stdlib, Pydantic |
| `packages/strategies` | versioned developer-authored strategies and golden fixtures | `strategy_sdk`, engine types |
| `packages/risk` | Risk Guard, limits, decisions, guard protocol | engine types, `core` |
| `packages/brokers` | `BrokerGateway`, MT5 terminal adapter, simulated adapter | `core` |
| `packages/marketdata` | provider interface, Parquet store, symbol specs | `core` |
| `packages/news` | provider interface, Forex Factory feed, normalization, gates | `core` |
| `apps/api` | HTTP/WS, auth, repositories, use cases, admin, WS hubs | all packages |
| `apps/bot` | Telegram commands, notifications, delivery loop, deep links | `core`, API client |
| `apps/worker` | arq backtest/paper jobs, sync, supervisors, health heartbeat | all packages |

CI enforces that `engine`, `strategy_sdk` and `risk` never import `apps.*`, never perform
network/DB/filesystem I/O and never read the wall clock.

## Runtime services

- `api`: FastAPI with security headers, CORS, rate limits, maintenance mode, admin audit middleware,
  REST routers and three WebSocket streams (account, instance, backtest). `/healthz` is liveness and
  `/readyz` checks Postgres/Redis.
- `bot`: aiogram long polling, `/start`, `/app`, `/help`, deep links and a notification delivery loop
  that marks `notifications.delivered_at`.
- `worker`: arq `backtest_task`, paper runner/checkpoint jobs, news sync, data sync, terminal
  supervision and a 30-second health heartbeat consumed by admin health.
- `web`: Vite build served by Caddy; route-level lazy chunks keep the initial JS at 169 KB gzip.
- `postgres` and `redis` are private in production; only Caddy exposes 80/443.

## Key flows

1. **Auth:** Telegram `initData` -> HMAC verification with max age -> short-lived JWT -> user-scoped
   repository access. Admin routes additionally check `role=admin` and audit the action.
2. **Account monitoring:** investor login is validated, credentials are envelope-encrypted, and a
   read-only MT5 gateway streams account/positions -> API snapshot -> WebSocket -> Mini App.
3. **Backtest:** API validates instance/version/params -> cache key (params, data version, engine)
   -> arq job -> pure engine replay -> compressed artifacts + JSON summary -> progress WebSocket ->
   bot notification.
4. **Paper:** the worker runtime polls the platform MT5 data terminal, restores the checkpoint,
   feeds closed candles through the same engine and simulated execution, applies the per-instance
   Risk Guard/session/news gate, and records virtual trades/equity. `flatten_requested` closes the
   simulated book.
5. **Live:** strategy intent -> Risk Guard (limits, daily/weekly loss, drawdown, consecutive losses,
   news gate, sessions) -> execution -> BrokerGateway -> confirmation -> reconciliation. Orders are
   idempotent and persisted before submission.
6. **News and sessions:** news sync stores normalized events; NewsGate blocks new entries around
   high-impact events. Session windows are DST-aware and evaluated in the user's timezone.
7. **Versioning:** published strategy versions are immutable with content hashes. Instances pin a
   version and parameters; upgrade/rollback is atomic and audited.
8. **Admin:** users, instances, global STOP ALL, maintenance, flags/ceilings/quotas, broadcast,
   market-data coverage/quality/re-sync/CSV, news health/sync/CSV, logs/audit and component health.

## Data and security

- PostgreSQL 16 is the system of record. Money uses `Decimal`; timestamps are UTC; user-facing times
  use the user's IANA timezone.
- Candle data is Parquet per broker/symbol/month under `data/candles/`; higher timeframes derive
  from M1. Backtest artifacts store equity/trades with a JSON summary in the DB.
- Broker credentials use AES-256-GCM envelope encryption with per-record data keys, AAD binding to
  the account and key ids. Previous keys remain readable during rotation; see the
  [key rotation runbook](runbooks/key-rotation.md).
- Tenant isolation is enforced in repositories and tested with IDOR matrices. Tokens, credentials
  and sensitive fields are scrubbed from logs. CSV imports are size-capped; JSONL logs are 0600.
- The repository is public; no real secrets, broker credentials or customer data belong in git.

## Deployment topology (target, not yet deployed)

Single Ubuntu 24.04 VPS in Germany, Docker Compose, Caddy for TLS. The host also runs the live
`signal-trader` stack. Smart uses a separate directory (`/home/smart/app`), Compose project
`smart`, host ports from 8081, its own Postgres volume and its own Caddy site block. Never edit,
restart or prune `signal-trader`; see [VPS isolation](runbooks/vps-isolation.md).

Containers: `api`, `bot`, `worker`, `web` static build behind Caddy, `postgres`, `redis`, and
isolated MT5 terminal containers under Wine/Xvfb with resource limits. Capacity is measured with
`MAX_ACTIVE_TERMINALS`; the P6 spike measured roughly 193 MB / 8% CPU per terminal plus ~60 MB for
Python.

## Observability

- Structured JSON logs with request id, user id and secret scrubbing; admin log search tails a
  bounded file and audit search queries the append-only table.
- `/healthz`, `/readyz`, component health in the admin dashboard, worker heartbeat every 30 s.
- Load/performance evidence in [performance](verification/performance.md); reliability drills in
  [reliability](verification/reliability.md); security review in
  [security-review](verification/security-review.md).

## Non-goals for 1.0.0

No MT4, MetaApi, payments, copy-trading, social features, AI strategies, user-authored strategy
code or manual position closing. Interfaces exist so these can be added without rewrites.

## Decision records

See [ADRs](adr/). Material decisions include the modular monolith (0001), Spec Kit layout (0002),
security baseline (0003), frontend stack (0004), MT5 connectivity (0005), the Wine/MT5 spike
(0006) and the keyless news source (0007).
