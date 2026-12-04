# Implementation Plan: Admin Panel

**Feature**: `010-admin`
**Status**: Planned
**Constitution**: principles IV, V, VI, VII

## Access control

- Admin status is server-side, derived from `ADMIN_TELEGRAM_IDS`; the JWT alone is not enough.
- A dedicated `require_admin` dependency guards every route; tests assert 403 for normal users.
- Admin routes live under `/api/v1/admin/*` and the SPA route `/admin`; both check the role.
- No impersonation. Support views are read-only and audited with the target user id.

## Surfaces

| Area | Data source | Key actions |
|------|-------------|-------------|
| Dashboard | metrics/health tables | view only |
| Users | users/instances/runs | search, view, suspend, limits |
| Strategies | strategy versions | publish, deprecate, force-stop, adoption |
| Instances | instances/events | filter, pause/stop, global stop, maintenance |
| Data | coverage/quality manifests | re-sync, CSV import |
| News | provider health/events | import, retry |
| Logs | structured logs/audit | search, filter, export |
| Flags | platform settings | edit with confirmation/audit |
| Broadcast | bot queue | preview, target, send |

## UI/UX

- Desktop-first layout: sidebar + content, max width, dense but calm tables, filters in a toolbar.
- Same tokens/components as the Mini App; charts for queue/health; no fake data.
- Destructive actions: confirm sheet with target summary; global stop requires typing `STOP`.
- Every table has loading/empty/error states, pagination and a request id in error details.
- Persian/English labels only if the admin locale is supported; default English is acceptable
  because the admin is the owner, but the design system still applies.

## Backend services

- Metrics/health are read from dedicated tables/Redis keys updated by workers/terminals, not by
  querying Prometheus only (optional Prometheus remains a secondary source).
- Log search queries the structured log store with a redaction filter; never returns raw payloads.
- Platform flags are versioned rows with an audit trail; the API caches them briefly and invalidates
  on write. Hard limits are clamped in the Risk Guard (P8).
- Broadcast builds a target set, renders fa/en templates, enqueues per-user notifications and
  records delivery counts.

## Security

- Admin actions use CSRF-safe JWT + same-origin checks; rate-limited.
- Support views never select credential columns; a repository projection enforces it.
- Audit rows include actor, target, action, before/after (redacted) and request id.
- Global stop and force-stop are idempotent and safe to retry.

## Testing

- Integration: every admin route 403 for a normal user; audit row for every mutation.
- Unit: flag clamping, broadcast targeting, log redaction, coverage/quality summaries.
- Frontend: dashboard/table states, confirmations, RTL if fa is enabled.
- Security: no secret in any admin response/log; IDOR on target ids.
- E2E: admin login fixture -> suspend user -> global stop -> broadcast preview.

## Risks

- Accidental destructive action: typed confirmation, target preview, idempotency.
- Log leakage: projection + scrubber + test; never expose raw exception text.
- Health staleness: show `as of` timestamps and degrade visibly.
- Scope creep into a full BI tool: build only ADM-1..9; no custom query builder.
