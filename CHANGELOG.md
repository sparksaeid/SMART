# Changelog

All notable changes to Smart are documented here. The project follows Semantic Versioning and
Conventional Commits. The first release target is `1.0.0`; it is unreleased until the P11/P12
gates pass and `v1.0.0` is tagged.

## [Unreleased] - 1.0.0

### Added

- Spec Kit workspace, canonical constitution, feature contracts, traceability gates and 1.0.0
  release state.
- FastAPI API, aiogram bot, arq worker and React Telegram Mini App with fa/en and RTL/LTR.
- Pure backtest/paper/live engine, strategy SDK, Smart EMA/ATR strategy, versioned catalog and
  immutable publish/upgrade/rollback flow.
- Market-data store, coverage/quality/re-sync/CSV tooling, keyless economic calendar, NewsGate,
  DST-aware sessions and an independent Risk Guard with per-user limits and emergency stop.
- Accounts and read-only MT5 monitoring, paper trading with checkpoints, backtest results and
  compare, notifications and settings.
- Admin desktop shell: users, instances, global STOP ALL, maintenance, flags/ceilings/quotas,
  broadcasts, strategies, market data, news, logs and audit.
- Security review, privacy export/delete, reliability drills, load/WS probe, bundle/FCR budgets,
  accessibility/RTL audit, design review, backups/restore, key rotation and docs/runbooks.

### Security

- Telegram initData verification, short-lived JWT, tenant isolation, rate limits, CSP/CORS/security
  headers and admin audit.
- AES-256-GCM envelope encryption for broker credentials with key rotation support; secrets are
  scrubbed from logs and never committed.
- CSV size caps, 0600 JSONL logs, export without credentials and terminal stop on deletion.

### Notes

- Nothing is deployed. The shared VPS `185.110.189.121` runs the live `signal-trader` stack and
  must remain untouched until the owner approves a post-1.0.0 deployment.
- Release evidence lives in `docs/verification/`; `v1.0.0` is tagged only after T-011-10..12 pass.
- Smart 2 is a separate project and is not used or modified.
