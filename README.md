# Smart

Smart is a Telegram Mini App and bot for running versioned forex strategies on MetaTrader 5
accounts. Users connect an investor-login account, tune a strategy in a generated form, backtest
any period, run it on paper, and - only after the paper and checklist gates - trade live.

**Status: release 1.0.0 is unreleased and not deployed.** Feature phases P1-P10 are complete; P11
hardening is finishing the documentation, release qualification and staging soak. No production
traffic is served and the trading flag is off by default for new deployments.

## Stack

- FastAPI, SQLAlchemy async, PostgreSQL 16, Redis 7, arq workers.
- aiogram bot and a React 19 / Vite Mini App with fa/en and RTL/LTR as first-class layouts.
- Pure Python engine shared by backtest, paper and live; independent Risk Guard.
- MetaTrader 5 terminals under Wine/Xvfb (no MetaApi in v1.0.0).

## Start here

- [Constitution](specs/000-constitution/constitution.md) - non-negotiable rules.
- [Spec workspace](specs/README.md) and [state](specs/state.json).
- [SRS](docs/source/SRS-1.1.md) - product source of truth.
- [Documentation index](docs/README.md).
- [API reference](docs/api.md) and [OpenAPI](docs/api/openapi.json).
- [Strategy authoring](docs/strategy-guide.md), [FAQ](docs/faq.md), [design system](docs/design/README.md).
- [Runbooks](docs/runbooks/), [ADRs](docs/adr/), [open questions](docs/open-questions.md).

## Local development

Requirements: Python 3.12 via `uv`, Node 22+, Docker Desktop, Git.

```powershell
uv sync --all-packages --dev
docker compose -f compose.yaml up -d
uv run alembic upgrade head
uv run uvicorn --factory smart_api.main:create_app --reload --port 8000
```

Bot and worker are optional for API/UI work:

```powershell
uv run python -m smart_bot.main
uv run arq smart_worker.main.WorkerSettings
```

Frontend:

```powershell
npm --prefix apps/web ci
npm --prefix apps/web run dev
```

## Verification

```powershell
uv run ruff check .
uv run ruff format --check .
uv run mypy .
uv run pytest

python scripts/sync_constitution.py --check
python scripts/check_traceability.py --check
python scripts/check_i18n_keys.py
python scripts/check_docs_links.py

npm --prefix apps/web run lint
npm --prefix apps/web run typecheck
npm --prefix apps/web run test
npm --prefix apps/web run build
npm --prefix apps/web run e2e
```

The full E2E suite covers en/fa x dark/light, accessibility, RTL, touch targets, reduced motion
and the admin desktop shell. API/load, reliability, backup/restore, security and performance
evidence lives in [`docs/verification/`](docs/verification/).

## Repository layout

```
apps/api, apps/bot, apps/worker   FastAPI, aiogram and arq entry points
apps/web                          React Telegram Mini App
packages/engine                   pure backtest/paper/live engine (no I/O)
packages/strategy_sdk             strategy contracts and schema helpers
packages/strategies               versioned developer-authored strategies
packages/brokers                 MT5 and simulated broker adapters
packages/marketdata, news        data provider ports and adapters
packages/risk                     independent Risk Guard
packages/core                     config, logging, crypto and shared types
specs/, docs/, deploy/, docker/  Spec Kit, docs, deploy and container assets
tests/                            cross-package unit, property, parity and integration suites
```

## Security and release

- Never commit secrets or real broker credentials. Use `.env` (ignored); production secrets live
  only on the host with mode 600.
- Broker credentials are envelope-encrypted; see [key rotation](docs/runbooks/key-rotation.md).
- The shared VPS `185.110.189.121` also runs the live `signal-trader` stack. Read
  [VPS isolation](docs/runbooks/vps-isolation.md) before any host work. Deployment is forbidden
  until `v1.0.0` is tagged and the owner approves.
- The repository is public. Do not add private data, credentials or customer content.

## License

Proprietary. The owner must choose a distribution license before any public distribution.
