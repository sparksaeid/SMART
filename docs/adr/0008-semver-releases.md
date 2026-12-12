# ADR-0008: Semantic-version releases

**Status**: accepted 2026-12-12
**Supersedes**: the "one unreleased 1.0.0 target" release rule

## Context

Smart `1.0.0` is deployed. Production hotfixes for Telegram `initData` were shipped before a new
version existed, which made the running code differ from the release tag. The owner requires every
future correction to ship as a semver release.

## Decision

- Use SemVer: MAJOR for breaking contracts, MINOR for backward-compatible features, PATCH for
  backward-compatible fixes and security patches.
- Every production change bumps the product version and includes a `CHANGELOG.md` entry and a
  `docs/releases/X.Y.Z.md` note.
- CI must be green on the release commit; the version-consistency gate must pass.
- Create a signed annotated tag `vX.Y.Z` on the release commit and deploy only images tagged with
  that version.
- Hotfixes follow the same path as a PATCH release; there are no untagged production changes.
- Record the deployed tag, image digests and verification in `docs/verification/`.

## Consequences

- Production is reproducible from a tag.
- Urgent fixes take one extra short release cycle but remain traceable.
- Rollback targets the previous tagged image and, when a migration is involved, the pre-release
  database dump.
