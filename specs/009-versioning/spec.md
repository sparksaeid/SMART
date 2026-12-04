# Feature Specification: Versioning and Upgrade Flow

**Feature**: `009-versioning`
**Phase**: P9
**Status**: Planned
**Source**: SRS 8.9; FR-080..FR-084
**Input**: Immutable semver strategy versions, pinned instances, update discovery, parameter diff,
backtest-both, upgrade and rollback.

## Why

Strategies evolve, but a user's running instance must never change silently. Versioning makes
changes explicit, reversible and researchable before they affect a running configuration.

## User stories

### US-1: Keep my instance stable (P1)

A user's instance stays pinned to its version when a new version is published; the catalog shows
the newer version but the instance keeps running unchanged.

**Independent test**: Publish v1.1.0 while an instance is pinned to v1.0.0; the instance's behavior
and params do not change.

### US-2: Understand and test an update (P1)

The instance shows an "Update available" card with changelog (fa/en), a parameter diff and a
one-tap "Backtest new version on my last period", which runs both versions and opens Compare.

**Independent test**: The diff lists new/removed/changed defaults; the comparison runs both
versions with the same period/params and shows the metric deltas.

### US-3: Upgrade or roll back safely (P2)

The user upgrades after confirmation; params migrate through `migrate_params()` and the instance
re-pins. A rollback to the previous pinned version is available within instance history.

**Independent test**: Upgrade changes the pin and migrated params atomically; rollback restores the
previous version/params and is audited.

### US-4: Handle deprecation (P2)

A deprecated version keeps working with a warning; the admin can force-stop a version, and the
user is told what happens and how to move forward.

**Independent test**: Deprecated instance shows a warning but runs; force-stop pauses it and
notifies with a clear reason.

## Requirements

- **FR-080**: Strategies MUST use SemVer; a published version MUST be immutable and hash-verified
  at load.
- **FR-081**: A user's instance MUST be pinned to a version; publishing a new version MUST NOT
  change running instances.
- **FR-082**: When a compatible newer version exists, the instance MUST show an update card with
  changelog (fa/en), parameter diff and a one-tap backtest-both flow; upgrade confirms and
  migrates params, then re-pins.
- **FR-083**: Upgrade MUST be reversible: rollback to the previous pinned version within the
  instance's history.
- **FR-084**: Deprecated versions MUST keep working with a warning; the admin MAY force-stop a
  version.
- **FR-058**: The comparison MUST be deterministic and use the same costs/data version (engine).
- **SEC-010**: Publish, upgrade, rollback and force-stop MUST be audited.

## Acceptance scenarios

1. **Given** an instance pinned to v1.0.0, **When** v1.1.0 is published, **Then** the instance
   still runs v1.0.0 and shows an update card.
2. **Given** an update card, **When** the user opens the diff, **Then** new/removed/changed params
   are listed with old and new defaults and fa/en changelog.
3. **Given** the user taps "Backtest new version", **When** the comparison completes, **Then** both
   versions used the same period/params/costs/data and Compare shows the deltas.
4. **Given** an upgrade, **When** confirmed, **Then** `migrate_params` runs, the pin and params are
   updated atomically, and a history row is written.
5. **Given** a rollback, **When** confirmed, **Then** the previous version and params are restored
   and the instance resumes the same state policy.
6. **Given** a force-stopped version, **When** its instance ticks, **Then** it is paused with a
   localized reason and the admin action is audited.

## Success criteria

- No published version can be mutated; a hash mismatch blocks execution.
- Upgrade/rollback are atomic and leave no mixed version/params state.
- The comparison uses identical inputs and produces a valid cached result.
- Every upgrade/rollback/force-stop has an audit entry and a user notification.
- Deprecated/force-stopped states are visually distinct and explained.

## Out of scope

User-authored strategies, automatic silent upgrades, multi-version A/B live running. Version
publication UI is admin (P10); P3 provides the CLI.

## Assumptions and dependencies

- P3 SDK `migrate_params`, manifest/hash and publish flow are accepted.
- P5 backtest/compare and P7 instance lifecycle are accepted.
- `min_engine_version` is enforced at load/publish.
