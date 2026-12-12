# Production 1.0.1 - Telegram Login Patch

**Date**: 2026-12-12
**Release**: `1.0.1` (patch)
**Tag**: annotated `v1.0.1` on the release commit
**Base**: `1.0.0` (`1738054`) plus the `initData` fixes
**Deployment**: `https://smarttraderbot.duckdns.org`

## Incident

The real Telegram Mini App returned `401` with "Could not sign you in". Generated test data passed
because the test helper used the same reversed HMAC order as the application.

## Fix

- `secret = HMAC_SHA256(key="WebAppData", message=bot_token)` per Telegram's documented algorithm.
- Accept the recent Ed25519 `signature` field when the bot-token HMAC excludes it.
- Log only the invalid reason and field names.

## Verification

| Gate | Result |
|------|--------|
| Known-vector HMAC test | pass |
| Unit/integration auth tests | pass |
| CI on the release PR | Python, frontend, E2E, spec gates, secret scan green |
| Production auth | correctly signed owner initData returns 200, role `admin` |
| Production health | `/healthz` and `/readyz` 200; web 200 |
| Version | `/healthz` and About report `1.0.1` |
| UI | home, paper, settings, admin; axe 0; RTL no overflow |
| Bot | menu button and message delivery verified |
| Database | no migration; existing data intact |
| signal-trader | untouched and healthy |

## Rollback

Set `SMART_VERSION=v1.0.0` in `/home/smart/app/.env`, rebuild/redeploy, or redeploy the previous
`smart-*:v1.0.0` images. No database change is involved.
