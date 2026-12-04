# Feature Specification: Admin Panel

**Feature**: `010-admin`
**Phase**: P10
**Status**: Planned
**Source**: SRS 19; ADM-1..ADM-9, FR-057, NFR-004, SEC-010
**Input**: A protected, desktop-friendly admin surface for users, strategies, instances, data,
news, logs, flags, broadcast and platform health.

## Why

A single operator must be able to support users, publish strategies, watch the system, stop risk
and respond to incidents without touching the database or server shell.

## User stories

### US-1: See the system at a glance (P1)

The admin sees active users/instances, running backtests, queue depth, error rate, terminal/feed
health and cost counters.

**Independent test**: Fixture metrics render; a failing component is visible with a timestamp.

### US-2: Support a user safely (P1)

The admin can search users, view limits/instances/runs (never credentials) and suspend/unsuspend,
with every action audited. No impersonation.

**Independent test**: A support view never exposes secrets; suspension blocks API access; audit
rows are created.

### US-3: Operate strategies and instances (P1)

The admin publishes/deprecates versions, sees adoption, force-stops an instance or all live
instances, and toggles maintenance/kill switches.

**Independent test**: The global emergency stop pauses live instances and notifies; a non-admin
gets 403; the action is audited.

### US-4: Operate data, news, logs and communication (P2)

The admin sees candle coverage/quality, triggers sync/import, checks news health, searches logs
and audit, edits limits/flags and sends a targeted broadcast with preview.

**Independent test**: A re-sync/import is recorded; broadcast preview matches delivery; logs are
filterable by user/instance/request id without secrets.

## Requirements

- **ADM-1**: Dashboard MUST show active users/instances, running backtests, queue depth, error
  rate, terminal/feed health and cost counters.
- **ADM-2**: Users MUST be searchable and viewable (no credentials), with suspend/unsuspend and
  limits/quotas; support view is read-only and audit-logged.
- **ADM-3**: Strategies MUST support publish (with checks), deprecate, force-stop, adoption by
  version and fa/en changelog editing.
- **ADM-4**: Instances MUST be listable/filterable, force-pausable/stopped, with a global
  emergency stop and maintenance toggle.
- **ADM-5**: Data MUST show a coverage map, quality report, re-sync trigger and CSV import.
- **ADM-6**: News MUST show provider health and manual import.
- **ADM-7**: Logs MUST be searchable by user/instance/request id; audit logs are append-only.
- **ADM-8**: Feature flags and platform limits (live flag, risk ceilings, quotas) MUST be editable.
- **ADM-9**: Broadcast MUST support preview, targeting and delivery through the bot.
- **FR-057**: Admin-configurable backtest concurrency, max period and daily quota MUST be exposed.
- **NFR-004**: Admin health views MUST read structured metrics/logs, not scrape the shell.
- **SEC-010**: Every admin action MUST be audited with actor, target, before/after (redacted) and
  request id.
- **SEC-005**: Admin reads of user data MUST be explicitly scoped and audited; no credential
  plaintext is ever visible.

## Acceptance scenarios

1. **Given** an admin Telegram id, **When** they open `/admin`, **Then** the dashboard renders;
   a normal user gets 403 and the attempt is logged.
2. **Given** a user search, **When** the admin opens the support view, **Then** only redacted
   profile/instances/runs appear and no credential field is returned.
3. **Given** a global emergency stop, **When** confirmed, **Then** all live instances pause within
   one batch, users are notified and the action is audited.
4. **Given** a strategy publish, **When** tests/golden fail, **Then** publishing is blocked with
   the failure reason.
5. **Given** a CSV import or re-sync, **When** it completes, **Then** coverage/quality reflect it
   and the action is recorded.
6. **Given** a broadcast, **When** the admin previews and sends, **Then** the target set, locale
   and delivery counts are visible and audited.

## Success criteria

- 100 % of admin mutations produce an audit row; no admin response contains a secret.
- The dashboard reflects queue/terminal/feed health within one scrape interval.
- Global stop reaches every live instance within one event batch.
- Admin pages meet the design system and are usable at 1024 px and 1440 px.
- Log search never exposes tokens/passwords/initData (scrubber test).

## Out of scope

User impersonation, arbitrary SQL/shell, billing, multi-admin roles beyond admin/owner, public
admin access. Admin UI is desktop-first but must not break on a tablet.

## Assumptions and dependencies

- P1 auth/roles/audit and P5/P6/P8 metrics exist.
- Admin IDs come from `ADMIN_TELEGRAM_IDS` (Q12).
- Destructive actions use confirmation and, where relevant, a typed phrase.
