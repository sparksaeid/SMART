# Architecture

Status: Phase 0 baseline. The SRS is authoritative; this document explains the shape of the
system and the boundaries every feature must respect.

## System context

```
Telegram Bot (aiogram)  ─┐
Telegram Mini App (React) ─► API (FastAPI, REST + WebSocket)
                              │
        ┌─────────────────────┼──────────────────────┐
        ▼                     ▼                      ▼
   PostgreSQL             Redis                 Object/file store
   (users, accounts,      (queues, cache,       (Parquet candles,
    runs, trades, audit)   pub/sub, locks)       run artifacts)
        ▲                     ▲
        └──── Workers (arq): backtest, paper/live runner, news sync, data sync
                              │
                    Strategy Engine (pure Python)
                              │
        BrokerGateway (MT5 terminal / simulated)   MarketDataProvider   NewsProvider
```

## Principles

- **Modular monolith:** one repository and one deployment, with explicit package boundaries.
- **Ports and adapters:** the engine and product services depend on interfaces, not on MT5,
  Telegram, HTTP or the database.
- **One execution path:** backtest, paper and live share strategy, risk, session, news and cost
  logic. Only the clock, market data source and execution adapter differ.
- **Async I/O:** FastAPI, SQLAlchemy async, arq and HTTP clients are async. The pure engine is
  synchronous and deterministic.

## Package boundaries

| Package | Responsibility | May import |
|---------|----------------|------------|
| `packages/core` | config, logging, crypto, shared types, errors | stdlib, Pydantic |
| `packages/engine` | clock, indicators, execution model, fill/cost model, portfolio | `strategy_sdk`, `core` |
| `packages/strategy_sdk` | `Strategy`, `Context`, `Intent`, params schema helpers | stdlib, Pydantic |
| `packages/strategies` | versioned strategies (Smart v1.0.0) | `strategy_sdk`, `engine` types |
| `packages/risk` | Risk Guard, limits, decisions | `engine` types, `core` |
| `packages/brokers` | `BrokerGateway`, MT5 terminal adapter, simulated adapter | `core` |
| `packages/marketdata` | provider interface, Parquet store, symbol specs | `core` |
| `packages/news` | provider interface, normalization, gates | `core` |
| `apps/api` | HTTP/WS, auth, schemas, repositories, use cases | all packages |
| `apps/bot` | Telegram bot, notifications, deep links | `core`, API client |
| `apps/worker` | arq jobs, supervisors, reconciliation | all packages |

Rules enforced in CI: `engine`, `strategy_sdk` and `risk` never import `apps.*`, never perform
network/DB/filesystem I/O and never read the wall clock.

## Data

- PostgreSQL 16 is the system of record: users, encrypted accounts, strategy versions and
  instances, runs, trades, equity points, news, audit and notifications.
- Redis 7 holds arq queues, WebSocket pub/sub, short-lived locks and rate limits.
- Candle data is Parquet per broker/symbol/month under `data/candles/`; higher timeframes are
  derived from M1. `data_version` is part of the backtest cache key.
- Backtest artifacts (equity series, trades) are compressed files with a JSON summary in the DB.
- Money uses `Decimal`; timestamps are UTC; user-facing times use the user's IANA timezone.

## Key flows

1. **Auth:** Telegram `initData` -> server HMAC verification -> short-lived JWT -> user-scoped
   repository access.
2. **Backtest:** API validates instance/version/params -> cache lookup -> arq job -> engine replay
   -> artifacts + summary -> WebSocket progress -> bot notification.
3. **Monitor:** a read-only MT5 gateway (investor login) streams account/positions -> API cache
   and WebSocket -> Mini App.
4. **Paper:** runner consumes live quotes, uses the same engine and simulated execution, stores
   virtual trades and equity.
5. **Live:** strategy intent -> Risk Guard -> execution service -> BrokerGateway -> confirmation
   -> reconciliation. Every order is idempotent and persisted before submission.

## Deployment topology (target, not yet deployed)

Single Ubuntu 24.04 VPS in Germany, Docker Compose, Caddy for TLS. The VPS is shared with the
live `signal-trader` stack. This project uses a separate directory, Compose project, host ports,
database volume and Caddy site block. See `docs/runbooks/vps-isolation.md`.

Containers: `api`, `bot`, `worker`, `web` (static build served by Caddy), `postgres`, `redis`,
and later MT5 terminal containers under Wine/Xvfb. MT5 terminals are resource-limited and
supervised; capacity is measured in the P6 spike.

## Non-goals for 1.0.0

No MT4, MetaApi, payments, copy-trading, social features, AI strategies, user-authored strategy
code, or manual position closing (Q10). The symbol, broker and news interfaces exist so these can
be added later without rewrites.

## Decision records

See `docs/adr/`. The SRS stack is fixed unless an ADR justifies a change.
