# Changelog

All notable changes to Smart are documented here. The project follows Semantic Versioning and
Conventional Commits. The first release target is `1.0.0`; it is unreleased until the P11/P12
gates pass and `v1.0.0` is tagged.

## [Unreleased] - 1.0.0

### Added

- Phase 0: Spec Kit 1.2.3 workspace, canonical constitution + generated mirror, 17 feature
  contracts (12 roadmap + 5 cross-cutting) and 197 ordered tasks.
- Requirements traceability: 105 FR/NFR/SEC/UX IDs mapped from spec to task to test, enforced by
  `scripts/check_traceability.py`.
- uv monorepo skeleton with 11 packages, ruff/mypy/pytest configuration and a lockfile.
- CI, pre-commit, gitleaks, `.env.example`, local Docker Compose for PostgreSQL 16 and Redis 7.
- Architecture, five ADRs, open questions, VPS isolation runbook and Phase 0 evidence.

### Security

- Security baseline ADR: verified Telegram initData, envelope-encrypted broker credentials, tenant
  isolation, read-only monitor gateways and secret scrubbing.
- No secrets or real credentials are committed; `.env` is ignored.

### Notes

- Nothing is deployed. The shared VPS `185.110.189.121` runs the live `signal-trader` stack and
  must remain untouched until the owner approves a post-1.0.0 deployment.
- Smart 2 is a separate project and is not used or modified.
