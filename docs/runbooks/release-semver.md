# Semver Release Runbook

Every production change ships as a semantic-version release. There are no untagged production
changes, including urgent hotfixes.

## Version rules

| Change | Bump | Example |
|--------|------|---------|
| Breaking API/config/data contract | MAJOR | `2.0.0` |
| Backward-compatible feature | MINOR | `1.1.0` |
| Backward-compatible fix/security patch | PATCH | `1.0.1` |

`1.0.0` is the first release; `1.0.1` is the Telegram login patch.

## Checklist

1. Branch from `main`; implement the smallest complete change with tests.
2. Bump every product version with:
   ```bash
   python scripts/bump_version.py X.Y.Z
   uv lock
   npm --prefix apps/web install --package-lock-only --ignore-scripts
   python scripts/check_version.py
   ```
3. Add a `CHANGELOG.md` section and `docs/releases/X.Y.Z.md` with fixes, verification,
   compatibility and rollback.
4. Run the full local gates and open a PR; CI must be green (including the version check).
5. Merge to `main`; record the release commit.
6. Create and verify the signed annotated tag on that commit:
   ```bash
   git tag -a vX.Y.Z -m "Smart X.Y.Z"
   git tag --verify vX.Y.Z
   git push origin vX.Y.Z
   ```
7. Deploy only tagged code. Set `SMART_VERSION=vX.Y.Z` in `/home/smart/app/.env`, rebuild the
   images, run migrations, restart, and confirm `/healthz` reports `X.Y.Z`.
8. Record deployment evidence in `docs/verification/` and update `specs/state.json`.
9. Keep the previous image tag and a database dump until the new release is verified.

## Hotfixes

An urgent production fix still follows the patch path. It may be a single small PR, but it must
bump the patch version, update the changelog/release note, pass CI, be tagged, and be deployed from
the tag. Never leave production on an untagged commit.

## Rollback

Redeploy the previous `SMART_VERSION` images and restore the pre-release database dump if a
migration is involved. See `docs/runbooks/rollback.md`.
