# API Reference

Base URL: `/api/v1`. The OpenAPI schema is [openapi.json](api/openapi.json); the running app also
serves `/docs` and `/redoc`.

## Authentication

- `POST /auth/telegram` exchanges Telegram `initData` for a short-lived bearer JWT.
- Send `Authorization: Bearer <token>` on every other request and WebSocket handshake.
- Admin routes also require the user's `role` to be `admin`.

## Errors

Errors use one envelope: `{"error": {"code", "message", "details", "request_id"}}`. Validation
failures return `422` with `details.fields`; rate limits return `429` with `Retry-After`.

## WebSockets

| Path | Purpose | Messages |
|------|---------|----------|
| `/api/v1/ws/accounts/{account_id}` | account equity/positions | `snapshot`, `heartbeat` |
| `/api/v1/ws/instances/{instance_id}` | instance state/decisions | `snapshot`, `decision` |
| `/api/v1/ws/backtests/{run_id}` | backtest progress/result | `progress`, `done` |

## Endpoints

| Method | Path | Summary | Access |
|--------|------|---------|--------|
| `GET` | `/api/v1/accounts` | List Broker Accounts | accounts · bearer |
| `POST` | `/api/v1/accounts` | Create Broker Account | accounts · bearer |
| `POST` | `/api/v1/accounts/validate` | Validate Account | accounts · bearer |
| `GET` | `/api/v1/accounts/{account_id}` | Get Broker Account | accounts · bearer |
| `DELETE` | `/api/v1/accounts/{account_id}` | Remove Broker Account | accounts · bearer |
| `GET` | `/api/v1/accounts/{account_id}/history` | Read History | history · bearer |
| `GET` | `/api/v1/accounts/{account_id}/history/export` | Export History | history · bearer |
| `GET` | `/api/v1/accounts/{account_id}/stats` | Read Stats | stats · bearer |
| `GET` | `/api/v1/admin/audit` | Search Audit | admin-logs · bearer |
| `POST` | `/api/v1/admin/broadcast` | Send Broadcast | admin-flags · bearer |
| `POST` | `/api/v1/admin/broadcast/preview` | Preview Broadcast | admin-flags · bearer |
| `GET` | `/api/v1/admin/data/coverage` | Data Coverage | admin-data · bearer |
| `GET` | `/api/v1/admin/data/health` | Data Health | admin-data · bearer |
| `POST` | `/api/v1/admin/data/import` | Import Csv | admin-data · bearer |
| `GET` | `/api/v1/admin/data/quality` | Data Quality | admin-data · bearer |
| `POST` | `/api/v1/admin/data/resync` | Data Resync | admin-data · bearer |
| `GET` | `/api/v1/admin/flags` | Get Flags | admin-flags · bearer |
| `PUT` | `/api/v1/admin/flags` | Set Flags | admin-flags · bearer |
| `GET` | `/api/v1/admin/health` | Admin Health | admin-health · bearer |
| `GET` | `/api/v1/admin/instances` | Search Instances | admin-instances · bearer |
| `POST` | `/api/v1/admin/instances/emergency-stop` | Emergency Stop | admin-instances · bearer |
| `POST` | `/api/v1/admin/instances/{instance_id}/pause` | Pause Instance | admin-instances · bearer |
| `POST` | `/api/v1/admin/instances/{instance_id}/stop` | Stop Instance | admin-instances · bearer |
| `GET` | `/api/v1/admin/logs` | Search Logs | admin-logs · bearer |
| `GET` | `/api/v1/admin/maintenance` | Get Maintenance | admin-maintenance · bearer |
| `PUT` | `/api/v1/admin/maintenance` | Update Maintenance | admin-maintenance · bearer |
| `GET` | `/api/v1/admin/news/health` | News Health | admin-news · bearer |
| `POST` | `/api/v1/admin/news/import` | Import News | admin-news · bearer |
| `POST` | `/api/v1/admin/news/sync` | Sync News | admin-news · bearer |
| `GET` | `/api/v1/admin/strategies` | List All Strategies | admin-strategies · bearer |
| `PUT` | `/api/v1/admin/strategies/{version_id}/changelog` | Edit Changelog | admin-strategies · bearer |
| `POST` | `/api/v1/admin/strategies/{version_id}/deprecate` | Deprecate | admin-strategies · bearer |
| `POST` | `/api/v1/admin/strategies/{version_id}/force-stop` | Force Stop | admin-strategies · bearer |
| `POST` | `/api/v1/admin/strategies/{version_id}/publish` | Publish Version | admin-strategies · bearer |
| `GET` | `/api/v1/admin/users` | Search Users | admin-users · bearer |
| `GET` | `/api/v1/admin/users/{user_id}` | Get User | admin-users · bearer |
| `PUT` | `/api/v1/admin/users/{user_id}/limits` | Set User Limits | admin-users · bearer |
| `POST` | `/api/v1/admin/users/{user_id}/suspend` | Suspend User | admin-users · bearer |
| `POST` | `/api/v1/admin/users/{user_id}/unsuspend` | Unsuspend User | admin-users · bearer |
| `POST` | `/api/v1/auth/telegram` | Telegram Auth | auth · public |
| `POST` | `/api/v1/backtests` | Submit | backtests · bearer |
| `GET` | `/api/v1/backtests` | List Runs | backtests · bearer |
| `POST` | `/api/v1/backtests/compare` | Compare | backtests · bearer |
| `GET` | `/api/v1/backtests/{run_id}` | Get Run | backtests · bearer |
| `POST` | `/api/v1/backtests/{run_id}/cancel` | Cancel | backtests · bearer |
| `GET` | `/api/v1/backtests/{run_id}/candles` | Get Candles | backtests · bearer |
| `GET` | `/api/v1/backtests/{run_id}/result` | Get Result | backtests · bearer |
| `GET` | `/api/v1/backtests/{run_id}/trades` | Get Trades | backtests · bearer |
| `GET` | `/api/v1/consent` | Get Consent | consent · bearer |
| `POST` | `/api/v1/consent` | Accept Consent | consent · bearer |
| `GET` | `/api/v1/data/coverage` | Get Coverage | data · bearer |
| `GET` | `/api/v1/instances` | List Instances | instances · bearer |
| `POST` | `/api/v1/instances` | Create Instance | instances · bearer |
| `GET` | `/api/v1/instances/{instance_id}` | Get Instance | instances · bearer |
| `POST` | `/api/v1/instances/{instance_id}/compare-versions` | Compare Instance Versions | instance-versions · bearer |
| `GET` | `/api/v1/instances/{instance_id}/config` | Read Instance Config | instance-config · bearer |
| `PUT` | `/api/v1/instances/{instance_id}/config` | Write Instance Config | instance-config · bearer |
| `POST` | `/api/v1/instances/{instance_id}/emergency-stop` | Emergency Instance | instances · bearer |
| `GET` | `/api/v1/instances/{instance_id}/events` | Instance Events | instances · bearer |
| `POST` | `/api/v1/instances/{instance_id}/live-checklist` | Accept Live Checklist | instances · bearer |
| `GET` | `/api/v1/instances/{instance_id}/live-eligibility` | Live Eligibility | instances · bearer |
| `POST` | `/api/v1/instances/{instance_id}/pause` | Pause Instance | instances · bearer |
| `POST` | `/api/v1/instances/{instance_id}/resume` | Resume Instance | instances · bearer |
| `GET` | `/api/v1/instances/{instance_id}/risk-decisions` | Risk Decisions | instances · bearer |
| `POST` | `/api/v1/instances/{instance_id}/rollback` | Rollback Instance Version | instance-versions · bearer |
| `POST` | `/api/v1/instances/{instance_id}/start` | Start Instance | instances · bearer |
| `POST` | `/api/v1/instances/{instance_id}/stop` | Stop Instance | instances · bearer |
| `GET` | `/api/v1/instances/{instance_id}/update` | Instance Update | instance-versions · bearer |
| `POST` | `/api/v1/instances/{instance_id}/upgrade` | Upgrade Instance Version | instance-versions · bearer |
| `GET` | `/api/v1/instances/{instance_id}/version-history` | Instance Version History | instance-versions · bearer |
| `GET` | `/api/v1/me` | Get Me | me · bearer |
| `DELETE` | `/api/v1/me` | Delete Me | me · bearer |
| `POST` | `/api/v1/me/export` | Export Me | me · bearer |
| `GET` | `/api/v1/news` | List News | news · bearer |
| `GET` | `/api/v1/news/health` | News Health | news · bearer |
| `GET` | `/api/v1/notifications` | List Notifications | notifications · bearer |
| `GET` | `/api/v1/notifications/preferences` | Get Preferences | notifications · bearer |
| `PATCH` | `/api/v1/notifications/preferences` | Update Preferences | notifications · bearer |
| `POST` | `/api/v1/notifications/read-all` | Mark All Read | notifications · bearer |
| `POST` | `/api/v1/notifications/{notification_id}/read` | Mark Notification Read | notifications · bearer |
| `GET` | `/api/v1/settings` | Get Settings | settings · bearer |
| `PATCH` | `/api/v1/settings` | Update Settings | settings · bearer |
| `GET` | `/api/v1/settings/about` | Get About | settings · public |
| `GET` | `/api/v1/strategies` | Get Catalog | strategies · bearer |
| `GET` | `/api/v1/strategies/{key}` | Get Strategy | strategies · bearer |
| `GET` | `/api/v1/strategies/{key}/versions/{version}` | Get Version | strategies · bearer |
| `GET` | `/healthz` | Healthz | ops · public |
| `GET` | `/readyz` | Readyz | ops · public |
