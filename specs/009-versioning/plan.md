# Implementation Plan: Versioning and Upgrade Flow

**Feature**: `009-versioning`
**Status**: Planned
**Constitution**: principles II, V, VII

## Model

- `strategy_versions.semver` unique per strategy; `status` draft/published/deprecated; immutable
  published rows; `content_hash`, `min_engine_version`, `changelog` (en/fa), `params_schema`.
- `strategy_instances.strategy_version_id` is the pin; `instance_version_history` stores
  from/to version, params before/after, actor, reason and timestamp.
- `params_migrations` are code in the strategy package (`migrate_params(old_version, old)`), never
  a free-form admin script.
- Compatibility: same major + `min_engine_version <= engine`; a major bump requires an explicit
  warning and may be blocked by policy.

## Update discovery

- On instance read, find the latest published compatible version for the strategy key.
- Compute a parameter diff: new fields (defaults), removed fields, changed defaults, type/range
  changes; localize titles from the schema.
- The card is informational; nothing changes until the user acts.

## Backtest-both and compare

- "Backtest new version on my last period" creates two runs with the same snapshot inputs:
  same period/symbols/timeframe/balance/leverage/costs/data_version; only the version/params
  differ.
- Runs use the P5 queue/cache; Compare shows deltas with the banner that metrics are historical.
- If the last period is missing/invalid, the UI asks for a period instead of guessing.

## Upgrade and rollback

- Upgrade transaction: lock the instance row, validate the target version/hash, run
  `migrate_params`, validate against the new schema, write history, update the pin/params, bust
  runner caches; commit atomically.
- A running instance is paused during the upgrade and resumed per policy; open paper/live positions
  follow the safe policy (P7/P13), never silently orphaned.
- Rollback uses the same path in reverse with the stored previous params; only the last N history
  rows are kept for UX, but the audit is append-only.
- Deprecated versions stay runnable; force-stop sets the instance to paused with a reason and
  notifies the user.

## API and UI

- `GET /instances/{id}/updates` -> available version, diff, changelog.
- `POST /instances/{id}/compare-versions` -> two run ids.
- `POST /instances/{id}/upgrade` -> target version, confirmation, idempotency key.
- `POST /instances/{id}/rollback` -> history id, confirmation.
- Admin: deprecate/force-stop endpoints (P10 UI).
- UI: update card -> changelog/diff -> backtest-both -> Compare -> upgrade/rollback confirmation.

## Testing

- Unit: diff computation, migration validation, compatibility policy, rollback params.
- Integration: publish -> update card -> compare -> upgrade -> rollback; concurrent upgrade
  attempts (one wins); force-stop notification.
- Security: only owner/admin can upgrade/rollback; IDOR matrix extended.
- Frontend: card/diff/compare/confirmation, fa/en and RTL; deprecation warnings.
- Golden: migrated instance produces the expected new-version result.

## Risks

- Migration bugs: validate migrated params and keep a rollback snapshot; test identity/rename/
  range changes.
- Compare apples-to-oranges: pin all inputs explicitly in the request and display them.
- Running-position safety: pause and apply the mode policy before re-pin; never change a live
  strategy mid-position silently.
- Version sprawl: limit the update card to the latest compatible version; history stays in admin.
