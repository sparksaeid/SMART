# Security Review - SMART 1.0.0

**Date**: 2026-12-08
**Scope**: auth, tenant isolation, credentials, logs, rate limits, headers, dependencies, admin.
**Result**: no open critical/high findings. Two low findings were fixed; accepted risks are listed.

## Automated evidence

| Check | Command | Result |
|-------|---------|--------|
| Python dependencies | `uv run pip-audit` | no known vulnerabilities (workspace packages skipped as local) |
| Frontend dependencies | `npm --prefix apps/web audit --omit=dev` | 0 vulnerabilities |
| Secret scan | CI `gitleaks detect --no-git --redact` | pass on every PR |
| Types/lint | `uv run ruff check .`, `uv run mypy .` | pass |
| Isolation | `uv run pytest tests/security -q` | tenant/IDOR, credential and scrubber suites pass |
| Rate limits | `uv run pytest tests/integration/test_rate_limits.py` | 429 with Retry-After, per-identity buckets |
| Headers | `tests/integration/test_rate_limits.py` header assertions | CSP/nosniff/frame/referrer/cache as designed |

## Manual review

- **Auth**: Telegram initData HMAC/freshness, short-lived JWT with a 32+ character secret, status
  checked on every request, suspension takes effect on the next call. No cookie auth, so CSRF is not
  applicable; CORS is an explicit origin list.
- **Admin**: one server-side role dependency, 403 enumeration for every `/api/v1/admin` operation,
  audit rows for every admin mutation and denied attempt. Admin reads of user data return no broker
  accounts or credentials.
- **Tenant isolation**: every user resource is filtered by `user_id`; the IDOR matrix covers
  parameterized API routes; foreign ids return 404.
- **Credentials**: AES-256-GCM envelope encryption with per-record keys, AAD binding, masked login
  and tail-only errors; plaintext never stored or returned.
- **Logs**: secrets are scrubbed before stdout and before the JSONL sink; the log/audit viewer is
  admin-only and the security test proves passwords/tokens do not appear in responses.
- **Files**: the opt-in JSONL log file is created 0600 on POSIX.
- **Admin inputs**: CSV imports are capped (5 MB market data, 1 MB news) to bound memory; broadcast
  text is sent as plain text, not parsed HTML/Markdown.

## Findings and disposition

| # | Severity | Finding | Disposition |
|---|----------|---------|-------------|
| 1 | Low | CSV payloads had no size cap | Fixed: `CsvImportRequest` max 5,000,000 chars; `NewsImportRequest` max 1,000,000 |
| 2 | Low | The JSONL sink inherited the process umask | Fixed: create/chmod 0600 on POSIX |
| 3 | Info | Admin audit rows are best-effort; a DB failure is logged but does not fail the request | Accepted: handler-specific audits still run; the generic row is defense in depth. Revisit if audit becomes a compliance requirement. |
| 4 | Info | Maintenance mode fails open when Redis is unavailable | Accepted: availability is preferred over locking out every user during a cache outage; admin auth and risk controls are independent. |
| 5 | Info | The admin console uses the same Mini App auth; there is no separate desktop login | Accepted for 1.0.0: one admin role from `ADMIN_TELEGRAM_IDS`; no impersonation. |
| 6 | Info | The log viewer scans a bounded file tail instead of an indexed store | Accepted: admin-only, read-only, capped at 5 MB/5000 lines per file. |

## Release blockers (not security findings)

- Q24: per-instance risk/session/news persistence and platform ceilings flowing into the running
  RiskGuard, plus worker handling of `flatten_requested`.
- Q25: a production historical candle provider for the admin re-sync trigger.

No critical/high issue is open. The above blockers prevent a 1.0.0 release claim until closed.
