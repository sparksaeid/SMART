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
| Q7 | Exact domain/subdomain and DNS A record for Caddy. | Placeholder `app.example.com`; never deploy with it. | Deployment, P12 |
| Q9 | Legal/licensing for a public bot operating on others' accounts. | Owner review before enabling live; disclaimers and easy regional disable. | Live launch, P13 |
| Q10 | Should users close positions manually from the app? | No in 1.0.0; monitor is read-only, live orders are strategy/risk driven. | Scope, P6/P13 |
| Q11 | Monetization, trials, plans? | No payments in 1.0.0; keep a `plan` column only. | Scope, P10 |

## New questions raised during Phase 0

| # | Question | Safe default in use | Needed by |
|---|----------|---------------------|-----------|
| Q12 | Telegram bot token, bot username and owner/admin Telegram IDs for Smart. | Empty env placeholders; bot starts only when configured. | P1 |
| Q13 | Aron demo/investor credentials for the Wine/MT5 spike. | Use owner-provided demo only; never commit or log them. | P6 |
| Q14 | VPS resource budget while `signal-trader` is live. | Read-only measurement first; no restarts or pruning; additive containers only. | P6/P12 |
| Q15 | GitHub remote and visibility. | Private by default; no remote is configured yet. | P0/P1 |
| Q16 | License for the repository. | Proprietary placeholder; owner decides before public distribution. | P12 |
| Q17 | Sentry and Grafana: enable in 1.0.0 or keep optional? | Optional, disabled by default; structured logs and `/metrics` first. | P11 |
| Q18 | Reuse anything from the previous SMART project? | **Resolved by owner 2026-12-04**: the previous project is now **SMART 2** and is completely separate. Do not read, edit, delete, migrate or reuse it. This repository is the new SMART. | P0+ |
| Q19 | Exact broker symbol suffixes and contract specs for Aron. | Config-driven mapping; verify in the P6 spike. | P4/P6 |
| Q20 | Which free economic-calendar feed for v1? | Provider interface + caching; choose and record in an ADR during P8. | P8 |

When an answer arrives: update this table, the relevant spec/plan/task, and the ADR if a
technical decision changed. Do not silently re-decide.
