# Deploy Runbook

**Do not deploy before `v1.0.0` is tagged and the owner approves.** The shared VPS also runs the
live `signal-trader` stack; read [VPS isolation](vps-isolation.md) first.

## Preflight (run locally, all must pass)

```powershell
git status --porcelain
git describe --tags --exact-match
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy .
python scripts/check_traceability.py --check
python scripts/check_docs_links.py
npm --prefix apps/web run lint
npm --prefix apps/web run typecheck
npm --prefix apps/web run test
npm --prefix apps/web run build
npm --prefix apps/web run e2e
docker compose -f compose.yaml config --quiet
```

`git status` must be empty and `git describe` must print `v1.0.0`. The local Compose config check
proves the Compose syntax; it does not deploy.

## Artifacts

- Build images tagged with the release commit: `smart-api:<sha>`, `smart-bot:<sha>`,
  `smart-worker:<sha>`, `smart-web:<sha>`.
- Push to the private registry; record the digests in the release evidence.
- Production/staging Compose references digests, never `latest`.
- The web image contains only the static `dist/` build; Caddy serves it.

## Staging (T-011-11)

Staging runs on the same host only after the owner authorizes it, isolated from production:

```bash
ssh smart-agent
sudo install -d -m 750 -o smart -g smart /home/smart/staging
cd /home/smart/staging
# .env.staging is mode 600 and contains synthetic/staging secrets only
docker compose -p smart-staging -f compose.staging.yml pull
docker compose -p smart-staging -f compose.staging.yml run --rm api alembic upgrade head
docker compose -p smart-staging -f compose.staging.yml up -d
curl -fsS http://127.0.0.1:8081/healthz
curl -fsS http://127.0.0.1:8081/readyz
```

Smoke: Telegram login, one backtest, one paper start/stop, account monitor snapshot, news page,
admin health and a broadcast preview. Then run the soak in T-011-11.

## Production (P12, after the tag and owner approval)

Production lives in `/home/smart/app`, Compose project `smart`, host ports from 8081, its own
Postgres volume and its own Caddy site block (`smarttraderbot.duckdns.org`). Never edit the
`signal-trader` block or containers.

```bash
ssh smart-agent
cd /home/smart/app
docker compose -p smart -f compose.yml pull
docker compose -p smart -f compose.yml run --rm api alembic upgrade head
docker compose -p smart -f compose.yml up -d
curl -fsS http://127.0.0.1:8081/healthz
curl -fsS http://127.0.0.1:8081/readyz
```

Caddy change is additive: add the new site block, run `caddy validate --config /etc/caddy/Caddyfile`,
reload Caddy only with owner approval, then smoke over HTTPS. Keep the previous image digests and
a database dump until the soak ends.

## Rollback

See [rollback](rollback.md). If migrations already ran and the old image cannot read the schema,
restore the pre-deploy dump instead of downgrading blindly.

## Verification record

Record the commit, image digests, migration revision, health output, smoke results and the owner
approval in `docs/verification/`. The preflight commands above are safe to run locally; production
commands are gated and must not be executed before the release tag.
