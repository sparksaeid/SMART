# Changelog

All notable changes to Smart are documented here. The project follows Semantic Versioning and
Conventional Commits. `1.0.0` is the first release; production deployment remains a separate
owner-approved action.

## [1.0.1] - 2026-12-12

### Fixed

- Corrected the Telegram Mini App `initData` HMAC key order to the documented
  `HMAC(key="WebAppData", message=bot_token)`; real Telegram login now works.
- Accept the recent Telegram `signature` field when the bot-token HMAC is computed without it.
- Log only the invalid `initData` reason and field names for diagnosis.

## [1.0.0] - 2026-12-11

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

### Fixed

- The Wine MT5 bridge serves concurrent API/worker clients, keeps the terminal logged in across
  client restarts, and revalidates the terminal before reuse.
- The Linux MT5 provider reconnects after a terminal or host-service restart instead of staying
  marked connected.
- A paper instance can be resumed after an emergency flatten without immediately flattening again.
- MT5 candle/history bounds are converted to server time, and rate arrays keep their column names
  across the bridge.

### Security

- Telegram initData verification, short-lived JWT, tenant isolation, rate limits, CSP/CORS/security
  headers and admin audit.
- AES-256-GCM envelope encryption for broker credentials with key rotation support; secrets are
  scrubbed from logs and never committed.
- CSV size caps, 0600 JSONL logs, export without credentials and terminal stop on deletion.

### Notes

- Nothing was deployed before the tag. Smart 1.0.0 is now deployed at
  `https://smarttraderbot.duckdns.org`; the live `signal-trader` stack on the same VPS is isolated
  and untouched. Live trading remains disabled/P13.
- Release evidence lives in `docs/verification/`; the annotated `v1.0.0` tag is created after the
  T-011-12 checklist and owner approval. Production deployment remains a separate action.
- Smart 2 is a separate project and is not used or modified.
