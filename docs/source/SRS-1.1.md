# SRS — "Smart" Strategy-Trading Platform (Telegram Mini App)

Version: 1.1 (owner decisions applied: self-hosted MT5 terminals, live enabled, brand defined) · Language of all code, comments, docs, commits: **English**. User-facing UI: **Persian (fa, RTL) + English (en, LTR)**.

---

## 0. How an AI agent must use this document (READ FIRST)

This SRS is the single source of truth for the whole project. The agent executing it is assumed to be a mid-strength model, so follow these rules strictly:

1. **Phase 0 of work = convert this SRS into a Spec-Kit workspace.** Do not start coding before that is finished and committed.
2. Split into **many small files** (each < 150 lines, one concern per file). Never create a giant file. Never merge unrelated topics.
3. Use Spec-Kit conventions: `constitution.md` (immutable principles), one `spec.md` per feature, `plan.md` per feature, `tasks.md` per feature. Section 25 gives the exact mapping.
4. Work **one task at a time**. Each task must be small (≤ ~1 hour of work, ≤ ~5 files touched), have an ID, acceptance criteria, and a test.
5. After each task: run tests + linter + type-check, commit with a Conventional Commit message, tick the task.
6. If anything in this SRS is ambiguous, **do not guess silently**: write the question to `docs/open-questions.md`, pick the safest default listed in Section 28, and continue.
7. Optional tooling, use only if available and only when it reduces complexity: the **codebase-memory MCP** (and its CLI) for navigating the repo; the **ponytail** skill (github.com/dietrichgebert/ponytail) to avoid over-engineering. Never over-engineer: build the simplest thing that satisfies the requirement, keep extension points where this SRS demands them.
8. Requirement IDs (`FR-xxx`, `NFR-xxx`, `SEC-xxx`, `UX-xxx`) must be referenced in specs, tasks, tests and commits.
9. Keywords: MUST / SHOULD / MAY follow RFC 2119.

---

## 1. Product vision

A **public, multi-user Telegram bot with a Mini App** that lets retail forex traders run professionally built, versioned trading strategies on **MetaTrader 5** accounts, **without** needing TradingView or MT5 analysis themselves. The user chooses a strategy, tweaks its parameters in a clean form, backtests it over any period with one tap, runs it on paper/demo, monitors positions and history in a beautiful dashboard, and (later, explicitly enabled) lets it trade a live account under strict risk controls.

Quality bar: the product must look and feel like a **multi-million-dollar fintech app** (think Apple/Revolut/Robinhood polish, TradingView-grade charts) — not a generic AI-generated admin template. UI/UX is a first-class requirement, equal to correctness.

### 1.1 Goals (v1.0.0)
- G1. Multi-user from day one; single-user deployment must be a config switch (`SINGLE_USER_MODE`).
- G2. Plugin-based, versioned strategies written only by the developer/admin; first strategy: **Smart**.
- G3. One execution engine shared by backtest, paper and live (identical strategy code path).
- G4. Backtest by choosing only a date range; platform supplies data.
- G5. Flat, auto-generated strategy settings forms (from a schema).
- G6. Per-user customizable risk management, enforced by an independent Risk Guard.
- G7. Read-only account monitoring ("Show my trades") via MT5 investor access, plus gated live trading (§8.8).
- G8. Economic-news filter, trading-session filter.
- G9. Admin panel for the developer.
- G10. Professional docs, tests, CI, deployability on a single Ubuntu 24 VPS.

### 1.2 Non-goals (v1.0.0)
- No AI/ML strategies (architecture must not prevent them later).
- No strategy creation inside the mini app (strategies are code, deployed by admin).
- No assets other than forex (symbols abstraction MUST allow more later). No MT4. Only one broker implementation, behind an adapter interface.
- No payments/subscriptions (hooks for plans MAY exist as a `plan` column, nothing more).
- No copy-trading, no social features.

---

## 2. Decisions & assumptions (confirmed by owner unless marked ASSUMED)

| # | Decision |
|---|----------|
| D1 | Telegram bot + Mini App; bot sends notifications, mini app is the main UI. |
| D2 | Public product, multi-tenant from the start. |
| D3 | Forex only, MT5 only, v1. |
| D4 | First broker: **Aron Groups** (MT5). Broker access is behind a `BrokerGateway` interface. |
| D5 | MT5 connectivity (**owner decision**): **self-hosted MT5 terminals running under Wine on the Ubuntu 24 VPS**. MetaApi is NOT used now; a `MetaApiGateway` adapter MAY be added later if user count grows (the `BrokerGateway` interface must make this a drop-in). See §13. |
| D6 | Strategies are authored and published only by the admin/developer. |
| D7 | Backtest data is provided by the platform; user selects only the period (and symbols/timeframe allowed by the strategy). |
| D8 | Mini app is bilingual (fa/en); everything else is English. |
| D9 | Settings UI is a **flat** auto-generated form (no category tabs/groups). |
| D10 | News via a free source, no API key for v1; provider interface so it can be swapped. |
| D11 | "Show my trades" uses the MT5 **investor (read-only) password**. |
| D12 | Deployment: single Ubuntu 24 VPS, Docker Compose. |
| D13 | (**owner decision**) Live trading is **enabled** in v1.0.0 (`LIVE_TRADING_ENABLED=true` default) but strictly gated: risk consent, mandatory paper period, trade-access credentials, Risk Guard, admin kill-switch. Paper, Monitor and Live are all shipped modes. |
| D14 | Smart strategy = SMA/EMA crossover with ATR-based stop, only for end-to-end system testing. |
| D15 | (**owner decision**) Backtest data is prepared by the platform **from the broker's own MT5 feed** (a platform-owned data terminal); users never upload data. |
| D16 | (**owner decision**) Product name **Smart**; palette, typography, motion and visual design are decided by this SRS (§16.8). Agent MUST follow them exactly. |
| D17 | Owner has a domain; HTTPS via Caddy on that domain (placeholder `app.example.com` in configs). |

---

## 3. Users & roles

| Role | Description | Key rights |
|------|-------------|-----------|
| `user` | Any Telegram user who opens the bot. | Own accounts, own strategy instances, own backtests, own settings. |
| `admin` | Developer/owner (Telegram IDs in `ADMIN_TELEGRAM_IDS`). | Everything in admin panel (§19): users, strategy releases, terminals, logs, global kill-switch. |

Identity = Telegram user ID (validated through Telegram `initData`, §20). No passwords for the app itself.

---

## 4. High-level architecture

```
Telegram ─► Bot (aiogram) ─────────────┐
Telegram Mini App (React SPA) ─► API (FastAPI, REST + WebSocket)
                                        │
        ┌───────────────────────────────┼─────────────────────────────┐
        ▼                               ▼                             ▼
   PostgreSQL                        Redis                    Object/File store
 (users, accounts,         (queues, pub/sub, cache,          (candle Parquet files,
  runs, trades, audit)      rate-limits, locks)               backtest artifacts)
        ▲                               ▲
        │                               │
   Workers (arq): ── backtest worker ── live/paper runner ── news sync ── data sync
        │
   Strategy Engine (pure Python library: no I/O inside)
        │
   BrokerGateway interface ──► Mt5TerminalGateway (Wine, v1)  |  Simulated  |  (later) MetaApiGateway
   MarketDataProvider interface ──► Broker terminal history (v1) | CSV import
   NewsProvider interface ──► free economic-calendar feed
```

Principles: **modular monolith** (one repo, clear package boundaries), engine is a pure library, all I/O via interfaces (ports & adapters), everything async where I/O-bound.

---

## 5. Technology stack (fixed unless a task justifies a change in `docs/adr/`)

- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async) + Alembic, PostgreSQL 16, Redis 7, `arq` (job queue), `aiogram` 3 (bot), `pandas`/`numpy` (backtest vectorized helpers), `pyarrow` (Parquet), `structlog`, `uv` for dependency management, `ruff` + `mypy --strict`, `pytest` (+ `pytest-asyncio`, `hypothesis` for engine invariants).
- **Frontend (Mini App):** React 18 + TypeScript (strict), Vite, `@telegram-apps/sdk` (or official `telegram-web-app.js`), TailwindCSS (design tokens via CSS variables), Framer Motion (animations), TanStack Query (server state), Zustand (UI state), React Router, `react-i18next`, **TradingView Lightweight Charts** (open source) for price/equity charts, `visx` or `recharts` for histograms/heatmaps, Zod, Vitest + Testing Library + Playwright (smoke/e2e).
- **Infra:** Docker Compose, Wine + Xvfb (MT5 terminals, §13), Caddy (auto-HTTPS), GitHub Actions CI, Sentry (optional), Prometheus metrics endpoint + Grafana (optional).
- **Why Python:** the strategy/backtest ecosystem and the developer's strategy authoring are Python-friendly.

---

## 6. Repository layout (monorepo)

```
smart/
├─ .specify/ or specs/          # Spec-Kit workspace (see §25)
├─ docs/                        # architecture, ADRs, runbooks, open-questions.md
├─ apps/
│  ├─ api/                      # FastAPI app (routers, deps, schemas)
│  ├─ bot/                      # aiogram bot
│  ├─ worker/                   # arq workers (backtest, runner, news, data)
│  └─ web/                      # React mini app
├─ packages/
│  ├─ engine/                   # strategy engine (pure, no I/O)
│  ├─ strategy_sdk/             # public base classes for authoring strategies
│  ├─ strategies/               # developer-authored strategies, one folder each, versioned
│  │   └─ smart/v1_0_0/
│  ├─ brokers/                  # BrokerGateway + adapters (metaapi, simulated)
│  ├─ marketdata/               # MarketDataProvider + adapters
│  ├─ news/                     # NewsProvider + adapters
│  ├─ risk/                     # Risk Guard
│  └─ core/                     # config, logging, crypto, i18n keys, shared types
├─ deploy/                      # compose files, Caddyfile, scripts
└─ tests/                       # cross-package integration tests
```

Rule: `engine`, `strategy_sdk`, `risk` MUST NOT import from `apps/*` or do network/DB I/O.

---

## 7. Domain model (core entities)

- **User**: id, telegram_id (unique), username, language (`fa|en`), timezone, role, status, plan, risk_ack_at, created_at.
- **BrokerAccount**: id, user_id, broker (`aron`), platform (`mt5`), login, server, access_level (`investor|trade`), encrypted_credentials (envelope encrypted), mode (`monitor|paper|live`), status, last_sync_at.
- **Strategy**: id, key (`smart`), name, description, status.
- **StrategyVersion**: id, strategy_id, semver, changelog (en+fa), params_schema (JSON Schema), default_params, min_engine_version, status (`draft|published|deprecated`), published_at.
- **StrategyInstance** (a user's configured run): id, user_id, account_id, strategy_version_id (**pinned**), params (validated against schema), symbols, timeframe, risk_profile_id, sessions_config, news_config, state (`stopped|paper|live|paused_by_risk`), created_at.
- **RiskProfile**: per-user/per-instance risk settings (see §11).
- **BacktestRun**: id, user_id, instance_snapshot (params+version), period_from, period_to, status (`queued|running|done|failed|canceled`), progress, result_summary (JSON), artifact_path, cache_key, created_at.
- **Trade**: id, instance_id|null, account_id, source (`backtest|paper|live|synced`), ticket, symbol, side, volume, open_time, open_price, sl, tp, close_time, close_price, commission, swap, profit, tags.
- **Order/Signal log**: signals emitted by strategies and what Risk Guard did with them (accepted/modified/rejected + reason).
- **EquityPoint**: timeseries per instance/account.
- **NewsEvent**: id, time_utc, currency, impact (`low|medium|high`), title, forecast, previous, actual.
- **AuditLog**: actor, action, entity, before/after (redacted), ip/ua, time.
- **Notification**: user_id, type, payload, delivered_at, read_at.

All tables: UUID v7 primary keys, `created_at`, `updated_at`, soft delete where user data is involved. Every user-owned row carries `user_id` and every query MUST be scoped by it (row-level scoping in repository layer; tests prove tenant isolation).

---

## 8. Functional requirements

### 8.1 Onboarding & auth
- FR-001 `/start` in bot: greet in user's Telegram language, button "Open app".
- FR-002 Mini app authenticates by verifying Telegram `initData` HMAC server-side on every session start; issues a short-lived JWT (15 min) + refresh via re-validation. Reject `auth_date` older than 24 h.
- FR-003 First launch shows: language choice (auto-detected), **Risk Disclosure & Consent** (§8.12), short 3-step intro carousel.
- FR-004 Language switch (fa/en) at runtime, persisted; RTL/LTR flips layout properly (use logical CSS properties).

### 8.2 Accounts (broker connections)
- FR-010 User can add an MT5 account: broker (Aron), server, login, **investor password** (default, read-only). 
- FR-011 Validate connection before saving; show friendly errors (wrong server, wrong password, timeout).
- FR-012 Credentials encrypted (§20). Never returned by API after saving; only masked login (e.g. `••••4821`).
- FR-013 Account page shows balance, equity, margin, free margin, leverage, currency, connection status (live dot), last sync.
- FR-014 User can disconnect/delete account; this wipes credentials and revokes provider-side connection.
- FR-015 Multiple accounts per user are supported by the model; UI in v1 MAY limit to 3 (config `MAX_ACCOUNTS_PER_USER`).

### 8.3 Show my trades (read-only monitor)
- FR-020 Open positions list (symbol, side, volume, open price, current price, SL/TP, floating P/L, duration) with live updates (WebSocket) and animated number transitions.
- FR-021 Trade history with filters: date range, symbol, side, result (win/loss), source; infinite scroll; export CSV.
- FR-022 Position detail sheet: mini chart with entry/exit markers, SL/TP lines, timeline.
- FR-023 Account-level stats: P/L today/week/month, win rate, profit factor, avg R, max drawdown, best/worst trade, calendar heatmap of daily P/L.
- FR-024 Works with investor password only; no trading calls are ever made in monitor mode (enforced at gateway level: monitor-mode gateway raises if a trade method is called).

### 8.4 Strategies catalog
- FR-030 Catalog lists published strategies with name, short description, current version, risk level tag, "Supports: symbols/timeframes".
- FR-031 Strategy detail: description, how it works (plain language), version history with changelog, sample performance (pre-computed backtest by admin, labeled "historical, not a guarantee").
- FR-032 Users create **Strategy Instances** from a strategy version: pick account (or paper), symbols, timeframe, then settings.

### 8.5 Strategy settings (flat auto-form)
- FR-040 Each strategy version declares `params_schema` (JSON Schema with UI hints, §9.3). The mini app renders **one flat, scrollable form** in schema order — **no categories, tabs, accordions or groups**. (Section dividers are NOT allowed; visual rhythm comes from spacing and typography only.)
- FR-041 Supported widgets: number input with stepper, slider (+value chip), segmented control, switch, select (bottom sheet), time range picker, multi-select chips (symbols, days), text (rare). Each field: label, helper text (en+fa), unit, min/max/step, default, "reset to default" affordance.
- FR-042 Live validation with inline messages; Save disabled until valid; dirty-state indicator; unsaved-changes guard.
- FR-043 A sticky bottom bar shows: "Backtest this", "Save", and a small **diff chip** ("3 changes") that opens a bottom sheet listing changed values.
- FR-044 Adding a new strategy or new parameter requires **zero frontend code** — only schema changes.
- FR-045 Settings can be saved as named **presets** per user per strategy (Conservative / Balanced / Aggressive provided by the strategy as defaults).
- FR-046 Search field at top of the form filters fields by label (useful because form is flat and may be long).

### 8.6 Backtesting
- FR-050 User selects: instance (or strategy+params), symbol(s), timeframe (from strategy-allowed list), **date range only** (quick chips: 1M, 3M, 6M, 1Y, YTD, custom), initial balance (default 10 000, editable), leverage, risk settings (from instance).
- FR-051 Platform supplies historical data (see §12.2) and validates coverage; if data missing for the range, tell the user the available range.
- FR-052 Submit → job queued → live progress (percent, current date being simulated, ETA) via WebSocket; user can leave and get a **bot notification** on completion. Cancelable.
- FR-053 Results are cached by `cache_key = hash(strategy_version, params, symbols, timeframe, period, costs_model, data_version)`. Identical request returns instantly.
- FR-054 Result screen: equity curve (with drawdown underlay), key metrics (net profit, return %, max DD, Sharpe, Sortino, profit factor, expectancy, win rate, avg win/loss, trades count, avg holding time, exposure), monthly returns heatmap, trade list, trades on a price chart with markers, distribution histogram of R-multiples, long vs short split, by-session and by-weekday breakdown.
- FR-055 Cost realism: spread (historical or per-symbol config), commission, swap, slippage model (configurable, default fixed small), contract specs (pip size, tick value, lot step, min/max lot) per symbol. Result labels the cost assumptions.
- FR-056 **Compare mode**: overlay two runs (e.g., v1.0.0 vs v1.1.0, or two param sets).
- FR-057 Limits: per-user concurrent backtests (default 2), max period length (default 5 years), daily quota (default 30). Admin-configurable.
- FR-058 Deterministic: same inputs → identical outputs (seeded randomness only).

### 8.7 Paper (demo) trading
- FR-060 A Strategy Instance in `paper` mode runs on live market data with a **simulated account** (virtual balance chosen by user) using the same engine and the same cost model. No orders reach the broker.
- FR-061 Paper positions/history appear in the same screens as live, with a clear "PAPER" badge.
- FR-062 **Live gating rule:** an instance cannot be switched to `live` until it has run in paper for at least `MIN_PAPER_DAYS` (default 7) AND the user has acknowledged a checklist. (Live is enabled in v1.0.0 but only through these gates, D13.)

### 8.8 Live trading (enabled in v1.0.0, strictly gated — D13)
- FR-070 Requires account `access_level=trade` (master/trade password), explicit second consent, and Risk Profile set.
- FR-071 Order flow: Strategy signal → Risk Guard → Execution service → BrokerGateway → confirmation → reconciliation. Orders MUST be idempotent (client order id) and reconciled against broker positions every N seconds.
- FR-072 Per-instance Start / Pause / Stop; **Emergency stop** per user (flat all or just stop new entries — user choice) and global admin kill-switch.
- FR-073 Position sizing by risk % per trade (default), fixed lot, or fixed money risk — chosen in Risk Profile.

### 8.9 Version management
- FR-080 Strategies are semver'd (`MAJOR.MINOR.PATCH`). A published version is **immutable** (hash-verified at load).
- FR-081 A user's instance is **pinned** to a version. Publishing a new version never changes running instances.
- FR-082 When a newer compatible version exists, the instance shows an "Update available" card: changelog (fa/en), **param diff** (new/removed/changed defaults), and a one-tap **"Backtest new version on my last period"** which runs both versions and shows Compare mode. Then "Upgrade" (confirm) migrates params using the version's `migrate_params()` function and re-pins.
- FR-083 Upgrade is reversible (rollback to previous pinned version within instance history).
- FR-084 Deprecated versions keep working but show a warning; admin MAY force-stop a version.

### 8.10 News filter
- FR-090 Economic calendar synced periodically (default every 30 min) into `NewsEvent`.
- FR-091 Per-instance news settings: enable; impact levels to avoid (default high); minutes before / after to block **new entries**; optional "close/ protect open positions before event" (move SL to breakeven or close) — default off; currencies auto-derived from the symbol (EURUSD → EUR, USD) with manual override.
- FR-092 News page: upcoming events timeline by day, impact color chips, currency filter, countdown to next high-impact, "affects my instances" badge.
- FR-093 Backtest honors the news filter only if historical news data exists for the period; otherwise result shows a banner "News filter not applied (no data)". (Historical news source = Q5.)

### 8.11 Sessions
- FR-100 Per-instance trading windows: define one or more time ranges per weekday in a chosen timezone (default: user's); presets: Tokyo, London, New York, London–NY overlap, 24/5.
- FR-101 Sessions page shows a 24-hour visual timeline (current time marker, open/closed state for each market session, overlap highlight) and the user's active windows.
- FR-102 Used identically in backtest, paper and live. Option per window: "block new entries only" vs "also close positions at window end".
- FR-103 Optional "avoid Friday late / Sunday open" toggles with configurable times.

### 8.12 Risk disclosure & consent
- FR-110 Blocking full-screen consent at first launch and before first live enablement: plain-language risk statement (trading leveraged products can lose all capital; past performance ≠ future results; no financial advice; not a licensed advisor; user is responsible). Requires scroll-to-end + explicit checkbox + button. Store versioned consent with timestamp, text hash, language.
- FR-111 Disclosure text is stored as content files (fa/en), versioned; re-consent on version bump.

### 8.13 Notifications (via the Telegram bot)
- FR-120 Types: backtest finished/failed, position opened/closed, risk guard triggered, instance paused/stopped, connection lost/restored, news-protection action, new strategy version available, admin broadcast.
- FR-121 User-configurable per type (on/off, quiet hours). Messages localized, concise, with deep-link buttons into the mini app.

### 8.14 Dashboard (home)
- FR-130 Home shows: account switcher, equity card with sparkline + day P/L (animated count-up), active instances list with status pills, open positions preview, next high-impact news countdown, quick actions (New backtest, New instance), recent notifications.
- FR-131 Empty states are designed (illustration/animation + one clear CTA), never blank.

### 8.15 Settings (app-level)
- FR-140 Language, timezone, theme (Auto/Dark/Light), haptics on/off, number format, notification preferences, data export (JSON/CSV), delete account & data (GDPR-style, with confirmation).
- FR-141 About: version, links to docs/support, legal.

---

## 9. Strategy SDK & plugin contract

### 9.1 Principles
- A strategy is a **pure decision function** over market data and state. It never talks to a broker, DB, network or clock directly. It receives a `Context` and returns **intents**.
- The engine (not the strategy) handles execution, costs, risk, sessions, news, and bookkeeping. This guarantees backtest == paper == live behavior.

### 9.2 Interface (illustrative; agent must finalize in `packages/strategy_sdk/`)

```python
class Strategy(ABC):
    key: ClassVar[str]                 # "smart"
    version: ClassVar[str]             # "1.0.0"
    Params: ClassVar[type[BaseModel]]  # pydantic model, source of params_schema
    timeframes: ClassVar[list[str]]    # allowed e.g. ["M15","H1","H4"]
    warmup_bars: ClassVar[int]         # bars needed before first decision
    symbols_hint: ClassVar[list[str] | None]

    def __init__(self, params: BaseModel): ...
    def on_bar(self, ctx: Context) -> list[Intent]: ...   # called on each CLOSED bar
    def on_tick(self, ctx: Context) -> list[Intent]: ...  # optional, default []
    @staticmethod
    def migrate_params(old_version: str, old: dict) -> dict: ...
```
- `Context`: read-only views — `bars(symbol, tf, n)`, indicators helper (`ctx.ind.sma(...)`, `ema`, `atr`, `rsi`, …), `position(symbol)`, `account` snapshot, `now` (engine clock, never wall clock), `symbol_spec`.
- `Intent` types: `Open(side, symbol, sl, tp, size_hint?, tag)`, `Modify(position_id, sl?, tp?)`, `Close(position_id|symbol, fraction=1.0)`, `Nothing`.
- Strategy MUST NOT mutate state outside its own instance attributes; state must be serializable (`get_state()/set_state()`) so a live runner can restart without losing context.
- Look-ahead protection: `ctx` exposes only closed bars up to `now`; engine tests MUST include a look-ahead canary strategy that fails if it can see the future.

### 9.3 Params schema & UI hints
Params are Pydantic fields; UI hints go in `json_schema_extra`:
```python
fast_period: int = Field(10, ge=2, le=200,
    title="Fast MA period", description="Bars for the fast moving average",
    json_schema_extra={"ui": "slider", "step": 1, "unit": "bars",
                       "i18n": {"fa": {"title": "...", "description": "..."}}})
```
Allowed `ui` values: `number`, `slider`, `switch`, `select`, `segmented`, `chips`, `time_range`, `text`. Every parameter MUST have en+fa title/description. The schema → form rendering is done by a generic `<SchemaForm/>` component (FR-040..046). Conditional visibility (`show_if`) is allowed and keeps the form flat (fields simply appear/disappear with animation).

### 9.4 Packaging, versioning & publishing
- Each version lives in `packages/strategies/<key>/v<MAJOR>_<MINOR>_<PATCH>/` with `strategy.py`, `CHANGELOG.md`, `manifest.json` (key, semver, engine compat, content hash), `tests/`, `golden/` (expected backtest output on a fixed dataset).
- Publishing is an **admin action** (CLI `smartctl strategy publish <key> <version>` and admin panel): runs tests + golden backtest, computes hash, writes `StrategyVersion` row. Immutable after publish.
- Loader verifies hash before importing; strategies run in the worker process (no user-supplied code ever executes — user only sends parameters).

### 9.5 First strategy: **Smart v1.0.0** (purpose: validate the whole system)
- Logic: trend-following **EMA crossover** (fast/slow) on closed bars; optional trend filter (EMA 200 slope); entry on crossover; **stop-loss = ATR(period) × multiplier**; take-profit = R-multiple of stop distance; optional trailing stop (ATR-based) and breakeven move; max 1 position per symbol; optional direction filter (long/short/both).
- Params (flat list): symbols, timeframe, fast_period, slow_period, use_trend_filter, trend_period, atr_period, sl_atr_mult, tp_rr, use_trailing, trail_atr_mult, use_breakeven, breakeven_trigger_rr, direction, max_spread_pips, (plus platform-level: risk %, sessions, news — these are NOT strategy params; they belong to the instance, §11/§8.10/§8.11).
- Presets: Conservative, Balanced, Aggressive.
- Owner may replace logic later; engine/tests must not depend on it.

---

## 10. Engine

- EN-1 **Event-driven simulator** core with a clock abstraction (`SimClock` / `LiveClock`) and an `ExecutionModel` abstraction (`Simulated` / `BrokerBacked`). Strategy and Risk Guard code are shared.
- EN-2 Bar-close driven by default; intrabar SL/TP resolution uses the lower-timeframe data if available, else a documented conservative rule (if both SL and TP touched in the same bar → assume SL first). Documented in `docs/engine/fill-model.md`.
- EN-3 Order lifecycle states: `intent → risk_checked → submitted → filled|rejected|canceled → managed → closed`.
- EN-4 Money math uses `Decimal` (or integer minor units) — never float for balances/P&L. Indicators may use numpy floats.
- EN-5 Position sizing, margin checks, lot step/min/max rounding, and contract specs applied per symbol.
- EN-6 Performance target: 1 year of M15 data on one symbol backtests in **< 10 s** on a 2 vCPU worker (vectorize indicators, avoid per-bar Python overhead where possible).
- EN-7 Engine emits a stream of **events** (bar, signal, order, fill, equity, risk) consumed by: backtest recorder, paper/live runner, WebSocket publisher, audit log.
- EN-8 Property tests: equity = balance + floating P/L; no negative volumes; no look-ahead; determinism; same strategy produces identical trades in backtest vs replayed-live over the same data (**parity test**, mandatory in CI).

---

## 11. Risk management (Risk Guard) — independent of strategies

Risk Guard sits between Intent and Execution. A strategy can never bypass it. It runs identically in backtest, paper, live.

### 11.1 User-customizable Risk Profile (flat form, same SchemaForm renderer)
- Position sizing mode: risk % of balance / fixed lots / fixed money risk; value.
- Max risk per trade (hard cap) and max total open risk.
- Max concurrent positions (global and per symbol); max lots per trade.
- **Daily loss limit** (% or money) → action: stop new entries / close all & pause until next day.
- **Weekly loss limit**, **max drawdown from peak** (equity-based) → pause + notify.
- Max trades per day; max consecutive losses → pause for N hours.
- Max spread filter; max slippage; min free margin %; margin level floor.
- Allowed/blocked symbols; allowed directions.
- Mandatory SL required (on/off; default ON); SL min/max distance sanity.
- Optional "profit lock": after daily profit target reached → stop for the day.
- Friday close-out, weekend flat options.
- Presets: Safe, Standard, Aggressive. Defaults are **conservative**; aggressive values require an extra confirmation sheet.

### 11.2 Platform hard limits (not user-editable, admin-editable)
Max risk per trade ceiling (e.g. 5 %), max leverage usage, max open positions per account, global kill-switch. Hard limits override user settings; UI shows the effective (clamped) value with an explanation.

### 11.3 Behavior
- RG-1 Every decision (accept/modify/reject) is logged with reason code + human-readable message in the user's language.
- RG-2 A triggered limit moves the instance to `paused_by_risk`, notifies the user, shows a banner, and requires explicit resume (or auto-resume at defined time).
- RG-3 Emergency stop: one big, always-reachable control in the instance screen (with haptic + confirmation).

---

## 12. Market data

### 12.1 Interface
`MarketDataProvider`: `get_candles(symbol, tf, from, to)`, `get_symbol_spec(symbol)`, `stream_quotes(symbols)`; adapters pluggable.

### 12.2 Backtest data (platform-supplied, from the broker — D15)
- Source: a **platform-owned "data terminal"** (an MT5 terminal logged into a platform demo/real account at the first broker, managed by admin). A `data-sync` worker pulls history (M1 bars incl. the per-bar spread field, symbol specs: digits, tick size/value, contract size, lot min/max/step, swap) for all supported symbols and stores it as **Parquet** per symbol/month under `data/candles/<broker>/<symbol>/`.
- Higher timeframes (M5…D1) are derived deterministically from M1. `data_version` (hash of coverage + last sync) is part of the backtest cache key.
- Quality checks after every sync: gaps (excluding weekends/holidays), duplicates, outliers, zero-volume runs, spread sanity; report visible in admin (ADM-5). Bad ranges are excluded and flagged.
- The broker limits how much history a terminal serves; the sync job MUST request deepest available history, record actual coverage per symbol, and the backtest UI MUST show the available range and refuse/clip beyond it with a clear message.
- User flow stays simple: user picks only the period. If data for the period is missing, show "Available: <from> → <to>".
- Supported symbols v1: configurable list (default: EURUSD, GBPUSD, USDJPY, AUDUSD, USDCAD, USDCHF, NZDUSD, XAUUSD). A mapping layer normalizes broker suffixes (e.g. `EURUSD.a`).
- Fallback: admin CSV import tool for gaps.

---

## 13. Broker connectivity

### 13.1 `BrokerGateway` interface
`connect`, `disconnect`, `get_account_info`, `get_positions`, `get_history(from,to)`, `get_symbol_spec`, `subscribe_quotes`, and **trade methods** (`place_order`, `modify_position`, `close_position`) — the latter only on gateways created with `access_level=trade`. All methods async, typed errors (`AuthError`, `Timeout`, `Rejected`, `Disconnected`), automatic reconnect with backoff, health reporting.

### 13.2 Adapters
1. **Mt5TerminalGateway (v1, owner decision D5):** MT5 desktop terminals run under **Wine** on the Ubuntu 24 VPS (headless via Xvfb), each controlled through a bridge process. Details in §13.4.
2. **SimulatedGateway:** paper trading and tests.
3. **MetaApiGateway (future, not built in v1):** only a documented stub + contract tests so it can be added when user count grows. Do NOT implement or depend on MetaApi now.

### 13.4 Terminal pool (self-hosted MT5 on Wine)
- TP-1 **Spike first (task T-006-01):** before building, the agent MUST prove on the VPS a minimal working chain: Wine + MT5 installed headless → login to the broker with investor credentials → read account info, positions, history, M1 rates → (demo account) place and close an order. Record the result and the chosen bridge as an ADR. Candidate bridges (agent picks one, documents why): (a) Windows Python + official `MetaTrader5` package running inside Wine exposed via a small RPC server (the `mt5linux`/rpyc approach); (b) an Expert Advisor in the terminal talking to the host over ZeroMQ/sockets. Prefer the simplest that works reliably.
- TP-2 **One terminal process per connected account** (an MT5 terminal holds one login at a time), each in its own isolated `WINEPREFIX` and data dir, started/stopped by a **TerminalSupervisor** service. Run in Docker containers (resource-limited) or systemd units; agent decides in the ADR.
- TP-3 TerminalSupervisor responsibilities: start on demand / on instance start, health checks (logged in? last tick age), auto-restart with backoff, idle shutdown for monitor-only accounts when nobody is watching (configurable), graceful shutdown, resource limits, per-terminal logs (scrubbed).
- TP-4 **Capacity guard:** config `MAX_ACTIVE_TERMINALS` computed from VPS RAM/CPU (budget roughly 300–600 MB RAM and a fraction of a core per terminal; measure in the spike and record). When full: queue or refuse new connections with a friendly message; admin sees utilization (ADM-1). The abstraction MUST make migrating terminals to more VPSs or to MetaApi possible later (terminal host is addressed by ID, not by local path).
- TP-5 Credentials are decrypted only when starting a terminal, passed via a private channel/tmpfile with 0600 perms (never CLI args, never logs), and removed after login.
- TP-6 Investor-login terminals expose only read methods (gateway enforces); trade methods only for `access_level=trade`.
- TP-7 Broker's terms: the owner must confirm the broker allows automated trading through MT5 on a VPS for client accounts (Q-list).
- TP-8 All gateway calls have timeouts, retries, circuit breakers; the runner treats a lost terminal as `Disconnected` and applies the safe policy (do not open new trades; existing SL/TP stay on the broker side).

### 13.3 Broker registry
`brokers.yaml` declares supported brokers (id `aron`, display name, MT5 server names list, symbol suffix rules, contract overrides). Adding a broker = config + (if needed) an adapter class. UI lists brokers from this registry.

---

## 14. News

- NP-1 `NewsProvider` interface; v1 adapter reads a **free, keyless economic-calendar feed** (e.g., the public weekly JSON feeds used by common calendars). Because such feeds are unofficial and can change or rate-limit, implement caching, retries, schema validation, a health indicator in admin, and a manual CSV import fallback.
- NP-2 Normalize to UTC; map currencies; impact levels; handle revisions (actual values arrive later).
- NP-3 Engine-level `NewsGate` computes "blocked windows" per instance; used in backtest (if data), paper, live.

---

## 15. Sessions

`SessionGate` evaluates trading windows in the user's chosen IANA timezone with DST handled correctly (tests around DST transitions mandatory). Standard market session definitions (Sydney, Tokyo, London, New York) are config data, not hard-coded.

---

## 16. UI/UX specification (critical)

### 16.1 Design direction
- **Feel:** premium, calm, fast, iOS-native-like. Dark theme is the hero (deep neutral background, subtle elevation via layered surfaces and soft borders, one accent color), with a polished light theme. Follows Telegram theme params when theme = Auto, and Telegram haptics.
- **Avoid "AI-slop":** no generic purple gradients, no emoji as icons, no default component-library look, no cluttered cards, no lorem/fake data, no inconsistent spacing. Every screen is deliberately composed.
- **Metaphors:** iOS-style grouped surfaces, large titles that collapse on scroll, bottom sheets with drag handle and spring physics, segmented controls, swipe actions on list rows, pull-to-refresh, haptic feedback on key actions (success/warning/impact).

### 16.2 Design system (build first, document in Storybook or a `/design` route)
- Design tokens (CSS variables): color (surface-0..3, text-1..3, accent, positive, negative, warning, info, chart palette), spacing scale (4-pt), radii (8/12/16/24), elevation, blur, motion durations & easings, z-index.
- Typography: Inter (latin) + Vazirmatn (Persian), tabular numerals for all financial figures, clear scale (largeTitle, title, headline, body, caption, mono-number).
- Components (build once, reuse): `Button`, `IconButton`, `Card`, `ListRow`, `Sheet` (bottom sheet), `Modal`, `Toast`, `Tabs/Segmented`, `Switch`, `Slider`, `NumberStepper`, `Select`, `Chip`, `Badge/StatusPill`, `Skeleton`, `EmptyState`, `AnimatedNumber`, `Sparkline`, `ProgressRing`, `Heatmap`, `Timeline`, `ChartContainer`, `SchemaForm`, `Banner`, `PullToRefresh`, `SwipeRow`.
- Icons: one consistent icon set (e.g., Lucide/Phosphor), custom SVG for brand.
- RTL: all layout uses logical properties; icons that imply direction are mirrored; numbers stay LTR inside RTL text; Persian digits optional by setting (default: locale-appropriate).

### 16.3 Motion rules
- Screen transitions: shared-axis/slide 250–350 ms with spring easing; sheets: spring; list items: staggered fade-up (≤ 40 ms stagger, cap 8 items).
- Numbers: count-up/rolling transitions for P/L and balance; color flash (green/red, 300 ms) on change.
- Charts: draw-in animation on first render; crosshair with haptic tick on scrub.
- Respect `prefers-reduced-motion`. Animations never block interaction; target 60 fps on mid-range phones.
- **Skeleton loaders** shaped like final content; no spinners except tiny inline ones.

### 16.4 Navigation
Bottom tab bar (5 tabs, with Telegram `MainButton/BackButton` integration):
1. **Home** (dashboard) 2. **Positions** (open + history) 3. **Strategies** (catalog + my instances) 4. **Backtest** (runs + new) 5. **More** (News, Sessions, Accounts, Settings, Help).
Admin panel is a separate route/app (§19), only reachable for admins.

### 16.5 Screens (each needs: purpose, layout, states: loading/empty/error/offline, interactions)
1. **Splash / Auth** — brand animation ≤ 1.2 s, then content (never blocks longer than needed).
2. **Consent & Intro** — risk disclosure, intro carousel, language.
3. **Home** — FR-130; equity hero card with sparkline and period toggle (1D/1W/1M/All), instances strip, positions preview, news countdown.
4. **Accounts** — list with status dot, add-account wizard (3 steps: broker → credentials (investor) → verify), per-account detail (stats, connection health, disconnect).
5. **Positions** — tabs Open / History; filters sheet; swipe row for details; position detail sheet with chart and markers.
6. **Account Stats** — KPI grid, equity curve, calendar heatmap, win/loss distribution.
7. **Strategies catalog** — large cards with subtle live preview of sample equity curve; detail page with versions & changelog.
8. **Instance setup/edit** — flat SchemaForm (FR-040..046) + instance-level sections rendered in the same flat style: symbols, timeframe, **risk profile**, **sessions**, **news** (as fields in one continuous list — no groups, per D9; use clear labels, e.g. "News: avoid high impact", "Session: London window"). Sticky action bar.
9. **Instance detail** — status pill, mode (Paper/Live), start/pause/stop, live equity, positions, signals/decisions log (human-readable, localized incl. Risk Guard reasons), version badge + "Update available" card.
10. **Backtest new** — period chips + custom range, symbols/timeframe, balance/leverage, "Run" with cost summary.
11. **Backtest running** — progress ring, simulated date ticker, mini live equity curve building up, cancel.
12. **Backtest result** — FR-054; tabs inside screen allowed here for *report sections* (Overview / Trades / Analysis) since it is a report, not a settings form; share-as-image button; "Compare" and "Save as preset" actions.
13. **Compare runs** — overlay charts + metric deltas.
14. **Version update flow** — changelog, param diff, backtest-both, upgrade/rollback.
15. **News** — FR-092. 16. **Sessions** — FR-101.
17. **Notifications center**. 18. **Settings** — FR-140. 19. **Help/FAQ** with glossary of terms (drawdown, profit factor, …) in simple language.
20. **Error/Offline/Maintenance** screens, designed.

### 16.6 UX rules
- Every number has a unit/currency; P/L uses +/− and color **and** an icon/sign (accessibility, not color-only).
- Destructive/live actions require confirmation with a deliberate gesture (hold-to-confirm for live start & emergency stop).
- Optimistic UI where safe; always show real state from server after.
- Plain-language copy, short sentences, no jargon without tooltip; translations written by a native-quality pass (provide `fa.json`/`en.json`, keys namespaced by screen).
- Accessibility: contrast AA, touch targets ≥ 44 px, screen-reader labels, focus order, dynamic text scaling doesn't break layouts.
- Performance budgets: first contentful render < 1.5 s on 4G; JS initial bundle < 250 KB gzip (route-level code splitting; charts lazy-loaded).

### 16.7 Chart specifications
- Equity chart: area + line, drawdown shaded below, benchmark optional, zoom/scrub, period toggle.
- Price chart: candlesticks (Lightweight Charts), trade markers (entry/exit arrows with P/L tooltip), SL/TP horizontal lines, session shading (optional), news event markers (optional), indicator overlays provided by the strategy for visualization (`strategy.plot_hints()`).
- Heatmap: monthly returns grid; calendar heatmap for daily P/L.
- Colors from design tokens; colorblind-safe alternate palette toggle.

---

### 16.8 Concrete visual identity (decided; follow exactly — D16)

**Brand:** "Smart". Tone: calm, precise, confident, trustworthy (money app). Character: "dark glass instrument panel" — deep blue-black surfaces, one electric-blue accent, green/red reserved ONLY for profit/loss semantics.

**Logo/wordmark:** wordmark "Smart" in Inter 700, tracking −2 %, with a small mark before it: a rounded square (radius 8) filled with accent, containing a white 2-point-stroke polyline of an upward zig-zag (3 segments). Provide as SVG in `apps/web/src/assets/brand/`. App icon = mark on dark surface-1.

**Color tokens (dark = default):**
| Token | Dark | Light |
|-------|------|-------|
| bg | #0A0D14 | #F3F5F9 |
| surface-1 | #111623 | #FFFFFF |
| surface-2 | #181F30 | #F7F9FC |
| surface-3 | #212A40 | #ECEFF5 |
| border | rgba(255,255,255,0.07) | rgba(10,20,40,0.08) |
| text-1 | #F2F5FB | #0C1220 |
| text-2 | #A5B0C5 | #4A566C |
| text-3 | #6C7890 | #7C879B |
| accent | #2F7BFF | #1F6BEE |
| accent-soft (bg tint) | rgba(47,123,255,0.14) | rgba(31,107,238,0.10) |
| positive | #21C48A | #12A672 |
| negative | #FF5A6A | #E5384A |
| warning | #FFB020 | #D9910A |
| info | #46C2FF | #1A9FE0 |
Chart palette (series): #2F7BFF, #21C48A, #FFB020, #FF5A6A, #8B9BFF, #46C2FF. Colorblind-safe alt: blue/orange pair. Telegram "Auto" theme: map Telegram `bg_color`/`text_color` only to bg/text-1 if contrast ≥ AA, otherwise keep tokens.
Rules: accent used for primary buttons, active tab, links, focus rings, key chart line — nothing else. No gradients except (1) a very subtle top-light on hero cards (surface-2 → surface-1, 4 % lightness delta) and (2) equity-area fill fading to transparent. No purple, no neon glow, no glassmorphism blur except sheets' backdrop (blur 20 px, 40 % dark).

**Typography:** Inter (Latin) + Vazirmatn (Persian), self-hosted (no CDN). Scale (px/line-height/weight): largeTitle 32/38/700, title 22/28/650, headline 17/22/600, body 15/22/400, caption 12/16/500, number-hero 40/44/650 tabular, number-md 20/24/600 tabular. Persian uses +1 px size and +2 line-height. All money/percent/price text: `font-variant-numeric: tabular-nums`.

**Shape & depth:** radii: chip 999, button 14, card 20, sheet-top 28, input 14. Spacing scale 4/8/12/16/20/24/32; screen horizontal padding 16; card padding 16; gap between cards 12. Elevation by surface color step + 1 px border (no heavy drop shadows); sheets: shadow 0 -8px 40px rgba(0,0,0,0.5).

**Motion tokens:** `ease-out = cubic-bezier(0.2,0.8,0.2,1)`; durations: tap 120 ms, small 200 ms, screen 300 ms, sheet spring {stiffness 380, damping 32}; stagger 35 ms (max 8). Button press = scale 0.97 + haptic `impact(light)`. Success = haptic `notification(success)`; risk-guard trigger = `notification(warning)`; error = `notification(error)`.

**Key screen layouts (top → bottom):**
- *Home:* large title "Good evening, <name>" (localized) · account switcher pill · **Equity hero card** (number-hero equity, day P/L chip with arrow, sparkline 80 px tall, period segmented 1D/1W/1M/All) · "Active strategies" horizontal snap-scroll cards (name, version badge, mode pill PAPER/LIVE, today P/L) · "Open positions" list (max 3 + "See all") · "Next news" card with countdown · bottom tab bar (blurred surface-1, 64 px, active tab = accent icon + label).
- *Instance setup:* collapsing large title · search field · flat SchemaForm rows (each row: label 15/600, helper 12 text-3, control right-aligned or below for sliders; 56 px min height; hairline separators) · sticky bottom bar (surface-1, border-top) with `Backtest` (secondary) and `Save` (primary) + diff chip.
- *Backtest result:* hero card (net profit number-hero colored, return %, mini equity) · KPI grid 2×N (caption label + number-md) · full equity chart with drawdown underlay · monthly heatmap · segmented [Overview | Trades | Analysis] · trade list rows (symbol, side chip, R, P/L).
- *Positions row:* left symbol + side chip; below: volume · open price; right: floating P/L (number-md, colored, animated) and duration (caption). Swipe → Details.
- *Status pills:* LIVE = positive tint + pulsing 8 px dot; PAPER = info tint; PAUSED = warning tint; STOPPED = surface-3 + text-2.
- *Empty states:* 96 px line-icon in text-3, one-line title, one-line helper, one primary button; subtle fade-in.
- *Bottom sheets:* drag handle 36×4, rounded top 28, content padded 16, primary action pinned at bottom.

**Iconography:** Lucide at 1.75 stroke, 20 px (24 px in tab bar). No emoji in UI.

**Review gate:** after finishing P1 (design system) the agent MUST render a `/design` showcase route with every component in dark/light × fa/en and capture screenshots into `docs/design/` before any feature screens are built.

---

## 17. API specification## 17. API specification (summary; agent writes full OpenAPI)

REST under `/api/v1`, JSON, OpenAPI auto-generated, consistent error format `{error:{code,message,details,request_id}}`, cursor pagination, ISO-8601 UTC timestamps, idempotency keys on POSTs that create jobs/orders.

Key groups: `/auth/telegram`, `/me`, `/consent`, `/accounts`, `/accounts/{id}/positions|history|stats`, `/strategies`, `/strategies/{key}/versions`, `/instances` (+ `/start|pause|stop|upgrade|rollback`), `/presets`, `/backtests` (+ `/{id}/cancel|result|trades`), `/news`, `/sessions`, `/notifications`, `/settings`, `/admin/*`.
WebSocket `/ws`: channels `account:{id}` (positions/equity), `instance:{id}` (events), `backtest:{id}` (progress), `notifications`. Auth via short-lived ws token. Heartbeats + auto-reconnect on the client.
Rate limits per user and per IP; stricter on auth, backtest submission and account validation.

---

## 18. Data & storage notes
- PostgreSQL for relational data; time-series equity points partitioned by month (or use TimescaleDB if justified by ADR).
- Candles in Parquet; backtest artifacts (equity series, trade list) stored compressed with summary in DB.
- Retention config: backtest artifacts (default 90 days, pinned ones kept), logs (30 days), audit (1 year).
- Migrations via Alembic; every migration reversible; seed script for dev data (fake data only in dev).
- Backups: nightly `pg_dump` + candle data snapshot to off-server storage; restore procedure documented and tested.

---

## 19. Admin panel (for the developer)

Separate protected route (`/admin`), same design system, desktop-friendly:
- ADM-1 Dashboard: active users, active instances, running backtests, queue depth, errors rate, MetaApi/terminal health, cost counters.
- ADM-2 Users: search, view (no credentials ever visible), suspend/unsuspend, set limits/quotas, impersonation-free support view (read-only view of a user's instances/runs, audit-logged).
- ADM-3 Strategies: list versions, publish new version (runs checks), deprecate, force-stop a version, view adoption by version, upload changelog (fa/en).
- ADM-4 Instances: list/filter, force pause/stop; **global emergency stop** (all live instances) and **maintenance mode** toggle.
- ADM-5 Data: candle coverage map, quality report, trigger re-sync, import CSV.
- ADM-6 News provider health & manual import.
- ADM-7 Logs: structured log viewer (filter by user, instance, request id), audit log viewer.
- ADM-8 Feature flags & platform limits (e.g., `LIVE_TRADING_ENABLED`, hard risk ceilings, quotas).
- ADM-9 Broadcast message to users (via bot) with preview and targeting.
Every admin action is audit-logged with actor and diff.

---

## 20. Security & privacy (non-negotiable)

- SEC-001 **Telegram initData** verified (HMAC-SHA256 with bot-token-derived key, constant-time compare, freshness check). Never trust client-supplied user IDs.
- SEC-002 **Envelope encryption** for broker credentials: per-record data key (AES-256-GCM) encrypted by a master key (KEK) held outside the DB (env/secret file with strict permissions; design allows swap to a KMS/Vault). Key rotation procedure documented. Credentials decrypted only in the process that connects, kept in memory only as long as needed.
- SEC-003 **Never log secrets**: central log scrubber (passwords, tokens, initData, JWT, keys); tests assert no secret appears in logs/errors/Sentry events.
- SEC-004 Read-only by default: gateways are constructed with an access level; trade methods are physically absent/raise in monitor mode. Live requires `LIVE_TRADING_ENABLED` AND per-account trade access AND consent.
- SEC-005 Strict tenant isolation: all queries user-scoped; integration tests attempt cross-tenant access (IDOR) on every endpoint.
- SEC-006 Input validation everywhere (Pydantic/Zod), output encoding, CSP headers, CORS locked to the mini-app origin, HTTPS only, secure headers via Caddy.
- SEC-007 Rate limiting, abuse protection, brute-force lockouts on credential validation attempts.
- SEC-008 Secrets via env/secret files, never in git; `.env.example` provided; pre-commit secret scanning (gitleaks).
- SEC-009 Dependency scanning in CI (pip-audit, npm audit), pinned lockfiles, minimal Docker images, non-root containers.
- SEC-010 Audit log for security-relevant events (login, account add/remove, live enable, settings changes, admin actions).
- SEC-011 Privacy: collect minimum data; user can export and delete all their data; deletion purges credentials and provider-side connections immediately.
- SEC-012 Public-product legal note: product must display disclaimers (§8.12) and must not present performance as guaranteed. Owner is responsible for jurisdictional licensing review (Q9); the system must make live mode easy to disable per-region/per-user.

---

## 21. Non-functional requirements

- NFR-001 Availability target 99.5 % (single VPS; documented recovery steps).
- NFR-002 API p95 < 300 ms (non-job endpoints); WebSocket updates < 1 s from source event.
- NFR-003 Scalability path: stateless API, horizontal workers, per-user instance sharding; no singleton assumptions in code.
- NFR-004 Observability: structured JSON logs with request/instance/run IDs, metrics (queue depth, run durations, gateway latency, error rates), health endpoints `/healthz` `/readyz`.
- NFR-005 Reliability: workers resume after crash (instance state persisted; backtest jobs retried/idempotent); graceful shutdown; reconciliation loop for live.
- NFR-006 Test coverage: engine/risk/sessions/news ≥ 90 % line coverage; overall ≥ 80 %; mandatory suites: unit, property, parity (backtest vs replay), integration (API+DB), tenant isolation, e2e smoke (Playwright) on key flows.
- NFR-007 Code quality: ruff, mypy --strict, eslint, tsc strict, prettier; no `any`/`type: ignore` without justification comment; max function ~40 lines, max file ~300 lines.
- NFR-008 Documentation: README, architecture doc, ADRs, runbooks (deploy, rollback, key rotation, restore, incident), API docs, strategy authoring guide, design system doc, user FAQ (fa/en).
- NFR-009 i18n: no hard-coded UI strings; CI check for missing keys between `fa.json` and `en.json`.
- NFR-010 Time: store UTC; display in user timezone; engine clock explicit.
- NFR-011 Deployment: `docker compose up` brings the whole stack; zero-downtime-ish deploy via rolling restart; DB migrations automated; one-command rollback.

---

## 22. Smart bot (Telegram) behavior

- Commands: `/start`, `/app`, `/status` (equity + open positions summary), `/stop` (emergency: pause user's instances, confirm), `/language`, `/help`.
- Inline buttons deep-link into the mini app screens (`startapp` params).
- Messages localized, short, with consistent tone; no spam (respect quiet hours, batching for bursts).
- Menu button opens the mini app.

---

## 23. Testing strategy (summary)

Unit (engine, indicators, risk, sessions DST, news gates, schema→form) · Property-based (engine invariants) · Golden tests (Smart v1.0.0 on fixed dataset must reproduce stored results) · Parity test (backtest vs replay-live) · Contract tests for `BrokerGateway` (run against Simulated and a recorded MetaApi fixture) · API integration with Postgres/Redis in CI · Tenant isolation suite · Frontend component tests + visual regression snapshots for design-system components · E2E smoke: onboarding → add account (mock) → create instance → run backtest → see result.

---

## 24. Phased roadmap (each phase ends with a demo-able increment; tasks are broken down inside Spec-Kit)

| Phase | Name | Outcome |
|-------|------|---------|
| P0 | Spec workspace | SRS converted to Spec-Kit files (§25), repo scaffold, CI, tooling, ADRs. |
| P1 | Foundations | Monorepo, config, logging, DB + migrations, auth via Telegram initData, i18n skeleton, design tokens + base components, bot `/start` + mini-app shell with navigation. |
| P2 | Engine core | Types, indicators, clock, simulated execution model, fill model, cost model, Risk Guard v1, Sessions & News gates (with fakes), property + parity tests. |
| P3 | Strategy SDK + Smart | SDK, schema→JSON Schema, loader + hash, Smart v1.0.0 with tests/golden, publish CLI. |
| P4 | Market data | Provider interface, Parquet store, sync worker, quality checks, symbol normalization. |
| P5 | Backtest product | Queue, worker, progress via WS, caching, results API, SchemaForm, backtest screens (new/running/result/compare), notifications. |
| P6 | Accounts & monitor | **Wine/MT5 spike + ADR**, TerminalSupervisor, Mt5TerminalGateway (read-only), data-sync terminal, encrypted credentials, add-account wizard, positions/history/stats screens, live WS updates. |
| P7 | Paper trading | Instance lifecycle, runner, simulated account, instance screens, decisions log. |
| P8 | Risk, sessions, news UX | Risk Profile form, Sessions page, News page + sync, enforcement end-to-end. |
| P9 | Versioning flow | Update-available, diff, backtest-both, upgrade/rollback. |
| P10 | Admin panel | ADM-1…9. |
| P11 | Hardening | Security review, load tests, backups/restore drill, polish pass on UX/animations/copy (fa/en), accessibility audit, docs finalization. |
| P12 | Release 1.0.0 | Staging soak, production deploy, runbooks verified. |
| P13 | Live trading | Trade-access gateway, execution service, idempotent orders, reconciliation, emergency controls, hold-to-confirm flows; first validated on a DEMO account for ≥ 2 weeks, then production-enabled per D13. |

Order note: P1→P2→P3→P4→P5 gives a working *backtest app* early (fast feedback on UX); P6+ adds broker features.

---

## 25. Spec-Kit conversion instructions (Phase 0 of the agent's work)

Create this structure (names fixed; each file small, linked by IDs):

```
specs/
├─ 000-constitution/constitution.md       # principles from §0, §20, §21 (immutable rules)
├─ 001-foundations/{spec,plan,tasks}.md
├─ 002-engine-core/...
├─ 003-strategy-sdk-smart/...
├─ 004-market-data/...
├─ 005-backtest/...
├─ 006-accounts-monitor/...
├─ 007-paper-trading/...
├─ 008-risk-sessions-news/...
├─ 009-versioning/...
├─ 010-admin/...
├─ 011-hardening-release/...
├─ 012-live-trading-flagged/...
└─ cross-cutting/{design-system,i18n,security,testing,devops}/...
```
Rules:
- `spec.md` = WHAT/WHY (user stories + FR IDs copied/summarized from this SRS + acceptance scenarios in Given/When/Then). `plan.md` = HOW (stack choices, interfaces, data models, file list). `tasks.md` = ordered checklist of tiny tasks `T-<feature>-<nn>` with: goal, files to touch, acceptance criteria, test to write, dependencies. Mark parallelizable tasks `[P]`.
- Where this SRS says "agent must finalize", the plan MUST record the final decision as an ADR in `docs/adr/`.
- Add `[NEEDS CLARIFICATION]` markers instead of inventing facts; collect in `docs/open-questions.md`.
- Keep a traceability matrix `specs/traceability.md`: requirement ID → spec → task → test.
- Constitution MUST include: engine purity, one code path for backtest/paper/live, Decimal money, no secrets in logs, tenant isolation, read-only default, tests-first for engine/risk, small files/functions, English-only code, UX quality bar (§16), no over-engineering.
- After conversion, the agent validates: every FR/NFR/SEC/UX ID appears in at least one task (script `scripts/check_traceability.py`).

---

## 26. Definition of Done (every task / feature)
1. Acceptance criteria met and demonstrated. 2. Tests written and passing (unit + relevant integration). 3. Lint, types, i18n-key check pass. 4. No secrets/logging violations. 5. UI changes checked at 360 px and 430 px widths, fa (RTL) and en (LTR), dark and light, loading/empty/error states, reduced-motion. 6. Docs/ADR updated. 7. Conventional commit; traceability updated.

---

## 27. UI "anti-slop" checklist (agent self-review before closing any UI task)
- Spacing follows the 4-pt scale; no stray margins. - One accent color, used sparingly. - Financial numbers use tabular figures and consistent decimals. - Every list/card has loading skeleton + empty state + error state. - Animations are purposeful (state change, hierarchy), ≤ 350 ms, springy not bouncy. - No placeholder text like "Lorem" or "Item 1". - Icons consistent in stroke/size. - Copy is human, short, localized. - Layout verified in RTL. - Compare against reference feel: iOS Settings/Wallet, Revolut, Robinhood, TradingView mobile.

---

## 28. Open questions & safe defaults (agent proceeds with the default and records the question)

| # | Question | Safe default |
|---|----------|--------------|
| Q1 | ~~Live in 1.0.0?~~ **Resolved: enabled** (D13). | — |
| Q2 | ~~MetaApi?~~ **Resolved: self-hosted MT5 on Wine** (D5). Does the broker allow automated trading on a VPS and many concurrent logins from one IP? | Assume yes; log in admin as a risk. |
| Q3 | How many users/terminals must the VPS support at launch (drives `MAX_ACTIVE_TERMINALS`)? | Measure in spike; default cap from measured RAM, soft launch with ≤ 20 active terminals. |
| Q4 | ~~Data source~~ **Resolved: broker feed via platform data terminal** (D15). | — |
| Q5 | Historical news data for backtests? | News filter in backtest disabled unless data exists; banner shown. |
| Q6 | ~~Brand~~ **Resolved:** name Smart; visual identity defined in §16.8. | — |
| Q7 | ~~Domain~~ **Resolved:** owner has a domain (D17). Needs: exact domain/subdomain and DNS A record to the VPS. | Placeholder `app.example.com` in `.env.example`. |
| Q8 | Smart strategy: owner's own logic instead of EMA crossover? | EMA crossover + ATR stop (§9.5). |
| Q9 | Legal/licensing for a public bot operating on others' accounts in target countries? | Owner review required before enabling live; disclaimers included. |
| Q10 | Should users manually trigger "close position" from the app (needs trade access)? | No, not in 1.0.0 (monitor is read-only). |
| Q11 | Monetization (plans, trials)? | Not in 1.0.0; `plan` column only. |
