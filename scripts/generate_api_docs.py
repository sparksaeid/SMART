"""Generate docs/api.md and docs/api/openapi.json from the FastAPI app."""

from __future__ import annotations

import json
from pathlib import Path

from smart_api.main import create_app

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OPENAPI = DOCS / "api" / "openapi.json"
MARKDOWN = DOCS / "api.md"

HEADER = """# API Reference

Base URL: `/api/v1`. The OpenAPI schema is [openapi.json](api/openapi.json); the running app also
serves `/docs` and `/redoc`.

## Authentication

- `POST /auth/telegram` exchanges Telegram `initData` for a short-lived bearer JWT.
- Send `Authorization: Bearer <token>` on every other request and WebSocket handshake.
- Admin routes also require the user's `role` to be `admin`.

## Errors

Errors use one envelope: `{"error": {"code", "message", "details", "request_id"}}`. Validation
failures return `422` with `details.fields`; rate limits return `429` with `Retry-After`.

## WebSockets

| Path | Purpose | Messages |
|------|---------|----------|
| `/api/v1/ws/accounts/{account_id}` | account equity/positions | `snapshot`, `heartbeat` |
| `/api/v1/ws/instances/{instance_id}` | instance state/decisions | `snapshot`, `decision` |
| `/api/v1/ws/backtests/{run_id}` | backtest progress/result | `progress`, `done` |

## Endpoints

"""


def endpoint_rows(spec: dict[str, object]) -> list[tuple[str, str, str, str]]:
    paths = spec["paths"]
    assert isinstance(paths, dict)
    rows: list[tuple[str, str, str, str]] = []
    for path, operations in sorted(paths.items()):
        assert isinstance(operations, dict)
        for method, operation in operations.items():
            if method not in {"get", "post", "put", "patch", "delete"}:
                continue
            assert isinstance(operation, dict)
            summary = str(operation.get("summary") or operation.get("operationId") or "")
            tags = ", ".join(str(tag) for tag in operation.get("tags", []))
            auth = "bearer" if operation.get("security") else "public"
            rows.append((method.upper(), path, summary, f"{tags} · {auth}"))
    return rows


def main() -> int:
    app = create_app()
    spec = app.openapi()
    OPENAPI.parent.mkdir(parents=True, exist_ok=True)
    OPENAPI.write_text(json.dumps(spec, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    rows = endpoint_rows(spec)
    table = ["| Method | Path | Summary | Access |", "|--------|------|---------|--------|"]
    for method, path, summary, access in rows:
        table.append(f"| `{method}` | `{path}` | {summary} | {access} |")
    MARKDOWN.write_text(HEADER + "\n".join(table) + "\n", encoding="utf-8")
    print(
        f"wrote {OPENAPI.relative_to(ROOT)} and {MARKDOWN.relative_to(ROOT)} "
        f"({len(rows)} operations)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
