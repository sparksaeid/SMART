# Smart

A multi-user Telegram bot with a bilingual Mini App for running versioned forex strategies on
MetaTrader 5 accounts. Users choose a strategy, tune it in a flat generated form, backtest any
period, run it on paper, monitor positions, and - only through strict gates - trade live.

**Status: Phase 0 complete - Spec Kit workspace and repository bootstrap. Phase 1 (foundations)
is next. No product code or deployment yet. Version 1.0.0 is not released.**

## Start here

- [Constitution](specs/000-constitution/constitution.md) - non-negotiable engineering rules
- [Spec index](specs/README.md) - feature contracts and current state
- [SRS](docs/source/SRS-1.1.md) - product source of truth
- [Architecture](docs/architecture.md)
- [Open questions](docs/open-questions.md)
- [ADRs](docs/adr/)

## Repository layout

```
apps/        FastAPI API, aiogram bot, arq worker, React Mini App
packages/    pure engine, strategy SDK, strategies, brokers, market data, news, risk, core
specs/       Spec Kit workspace (constitution + one spec/plan/tasks per feature)
docs/        architecture, ADRs, source SRS, runbooks, open questions
deploy/      Compose, Caddy and production assets (not deployed)
docker/      container build assets
scripts/     repository gates (constitution sync, traceability)
tests/       cross-package test suites
```

## Development

Requirements: Python 3.12 via `uv`, Node 22+, Docker Desktop, Git.

```powershell
uv sync --all-packages --dev
docker compose -f compose.yaml up -d
python scripts/sync_constitution.py --check
python scripts/check_traceability.py --check
```

Frontend:

```powershell
npm --prefix apps/web install
npm --prefix apps/web run dev
npm --prefix apps/web run lint
npm --prefix apps/web run typecheck
npm --prefix apps/web run test
npm --prefix apps/web run build
```

Deployment is forbidden until release 1.0.0.

## Security and privacy

This project handles brokerage credentials, Telegram identity and financial data. Never commit
secrets. Read the security principles in the constitution and `specs/cross-cutting/security/`.
The repository is private by default.

## License

Not decided yet. The owner must choose a license before any public distribution. See
`docs/open-questions.md`.
