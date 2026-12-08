# Open questions

The SRS says: never guess silently. Record the question, pick the safest default and continue.
Owner decisions are recorded here and reflected in the relevant spec/ADR.

## Resolved by the SRS

| # | Decision |
|---|----------|
| Q1 | Live trading is enabled in 1.0.0, strictly gated (D13). |
| Q4 | Backtest data comes from the broker feed via a platform data terminal (D15). |
| Q6 | Brand is Smart; visual identity is SRS 16.8 (D16). |
| Q8 | First strategy is EMA crossover + ATR stop (D14). |

## Open - owner input needed (safe default in use)

| # | Question | Safe default in use | Impact |
|---|----------|---------------------|--------|
| Q2 | Does Aron permit automated trading on a VPS and many concurrent logins from one IP? | Assume yes; record as a broker risk in the P6 spike. | Live/broker feature, P6/P13 |
| Q3 | How many users/terminals must the VPS support at launch? | Measure in the P6 spike; cap `MAX_ACTIVE_TERMINALS=20` for a soft launch. | Capacity, P6 |
| Q5 | Historical news data for backtests? | News filter is disabled in backtest unless data exists; show a banner. | Backtest realism, P5/P8 |
| Q7 | Exact domain/subdomain and DNS A record for Caddy. | **Resolved for now 2026-12-05**: `https://smarttraderbot.duckdns.org` with DuckDNS A record `185.110.189.121` confirmed in the DuckDNS dashboard. A custom `.ir` domain may replace it later. Local resolver reported `10.10.34.36` (local DNS/VPN), not the authoritative record. | Deployment, P12 |
| Q9 | Legal/licensing for a public bot operating on others' accounts. | **Owner approved live trading 2026-12-05**. Legal/licensing review is still recommended before production; disclaimers and easy regional disable remain mandatory. | Live launch, P13 |
| Q10 | Should users close positions manually from the app? | No in 1.0.0; monitor is read-only, live orders are strategy/risk driven. | Scope, P6/P13 |
| Q11 | Monetization, trials, plans? | No payments in 1.0.0; keep a `plan` column only. | Scope, P10 |

## New questions raised during Phase 0

| # | Question | Safe default in use | Needed by |
|---|----------|---------------------|-----------|
| Q12 | Telegram bot token, bot username and owner/admin Telegram IDs for Smart. | **Partially resolved 2026-12-05**: token provided and stored only in ignored `.env`; `getMe` verified `@s_m_a_r_t_trader_bot` and `/start`, `/app`, `/help` were set. The owner's numeric Telegram ID is still needed for `ADMIN_TELEGRAM_IDS`. | P1 |
| Q13 | Aron demo/investor credentials for the Wine/MT5 spike. | **Resolved 2026-12-07**: owner supplied demo credentials through an ignored local file; the spike used them without logging, and the file was deleted after the run. | P6 |
| Q14 | VPS resource budget while `signal-trader` is live. | Read-only measurement first; no restarts or pruning; additive containers only. | P6/P12 |
| Q15 | GitHub remote and visibility. | **Resolved 2026-12-05**: private repo `https://github.com/sparksaeid/SMART`; `main` and `001-foundations` pushed. At the owner's request the previous `sparksaeid/SMART` repo (SMART 2) was deleted from GitHub; local SMART 2 files were not touched. | P0/P1 |
| Q16 | License for the repository. | Proprietary placeholder; owner decides before public distribution. | P12 |
| Q17 | Sentry and Grafana: enable in 1.0.0 or keep optional? | Optional, disabled by default; structured logs and `/metrics` first. | P11 |
| Q18 | Reuse anything from the previous SMART project? | **Resolved by owner 2026-12-04**: the previous project is now **SMART 2** and is completely separate. Do not read, edit, delete, migrate or reuse it. This repository is the new SMART. | P0+ |
| Q19 | Exact broker symbol suffixes and contract specs for Aron. | Config-driven mapping; verify in the P6 spike. | P4/P6 |
| Q20 | Which free economic-calendar feed for v1? | **Resolved 2026-12-08**: keyless Forex Factory weekly JSON (`nfs.faireconomy.media`) behind the cached provider; schema and failure behavior are tested. | P8 |
| Q21 | Should MetaAPI be implemented for 1.0.0? | **Resolved by owner 2026-12-05**: No. v1 uses the VPS and self-hosted MT5 terminals under Wine; MetaAPI remains a documented future adapter only. | P6/P13 |
| Q22 | Multi-symbol backtests in 1.0.0? | The engine is single-symbol; the API rejects more than one symbol with 422 `single_symbol_only` and the UI must offer one symbol until a shared-portfolio engine lands. | P5/P6 |
| Q23 | Which exact MT5 terminal build/installer/template should the P6 demo check use? | **Resolved by owner 2026-12-07**: use the clean template read-only; the check passed. The bridge now applies the vendored Wine IPC patch, maps `trade_contract_size`, and normalizes the +2h Aron server clock to UTC. See `docs/verification/p6-demo-check.md`. | P6 |
| Q24 | Where do the risk/session/news settings persist and how does the worker consume them? | Safe default for now: the risk form, sessions page and news page are standalone, and the gate barrier exists in the engine. `GET/PUT` per-instance configuration, platform flag ceilings flowing into the per-instance RiskGuard, and worker consumption of `flatten_requested` are still required before the P13 live acceptance; no release claim until then. | P9/P11/P13 |
| Q25 | Which production provider supplies historical candles for the admin re-sync trigger? | Safe default for now: CSV import is the production data path; `/admin/data/resync` uses an injected `MarketDataProvider` and returns 503 `broker_unavailable` when none is configured. Wire the MT5 historical provider before P13 live acceptance. | P10/P11/P13 |

When an answer arrives: update this table, the relevant spec/plan/task, and the ADR if a
technical decision changed. Do not silently re-decide.
