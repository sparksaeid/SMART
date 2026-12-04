# Implementation Plan: Security and Privacy

**Feature**: `cross-cutting/security`
**Status**: Planned
**Constitution**: principle IV

## Identity

- Verify `initData` per Telegram docs: `secret = HMAC_SHA256("WebAppData", bot_token)`, then
  `HMAC_SHA256(secret, data_check_string)`, constant-time compare.
- Reject `auth_date` older than 24 h and future timestamps; store a short replay nonce in Redis.
- JWT HS256 with `JWT_SECRET`, 15 min TTL, `sub/jti/iat/exp`; refresh re-validates initData.
- Admin role from `ADMIN_TELEGRAM_IDS`, checked server-side on every admin route.

## Credential encryption

- `smart_core.crypto`: AES-256-GCM; per-record 32-byte data key; KEK 32 bytes from env/secret file;
  envelope = `{version, key_id, wrapped_key, nonce, ciphertext}`.
- AAD binds tenant/account id to prevent ciphertext swapping.
- Decrypt only in the terminal supervisor; write a 0600 temp file for the bridge; delete after
  login. Never pass via argv/env/logs.
- Rotation: add a new KEK version, re-wrap data keys in a background job, keep old versions for
  decrypt; test rollback.

## Tenancy

- `TenantContext` is required by repositories; a query without it is a type error.
- All tables have `user_id`; composite indexes start with it.
- The IDOR suite enumerates the FastAPI route table and tests a foreign id for every parameterized
  route, plus list/detail leakage.

## Input/output and headers

- Pydantic v2 strict models at the API boundary; Zod at the client; extra fields rejected.
- Error envelope with code/message/details/request_id; no stack traces or SQL.
- CORS allowlist from `WEB_ORIGIN`; CSP compatible with Telegram; HSTS, X-Content-Type-Options,
  Referrer-Policy, Permissions-Policy at Caddy.
- Uploads/CSV: size/type limits, formula-injection escaping on export.

## Secrets and dependencies

- `.env` ignored, mode 600 on the server; `.env.example` only placeholders.
- Gitleaks pre-commit + CI over tree/history; detect-private-key hook.
- pip-audit/npm audit in CI; lockfiles committed; Docker images non-root, minimal, pinned.
- A dependency exception requires an owner-approved note with expiry in `docs/security/`.

## Audit and privacy

- Audit table append-only (no update/delete grants for the app role beyond insert/select).
- Login, consent, account create/delete, live enable/disable, settings, admin actions, export/delete.
- Export: JSON/CSV of user-owned data, tenant-scoped, async job with a short-lived download.
- Delete: wipe credentials, stop terminals, revoke provider connections, soft-delete/anonymize
  required history per retention policy; return a receipt.

## Testing

- Unit: HMAC/JWT, replay, crypto round-trip/AAD, scrubber patterns, rate-limit math.
- Integration: auth flow, IDOR matrix, account ciphertext at rest, export/delete.
- Security: secret scan, dependency audit, header scan, monitor/trade capability split.
- Fuzz/property: malformed initData/JSON, oversized inputs, CSV injection.
- Drill: KEK rotation and restore; recorded in P11.

## Risks

- Telegram initData edge cases (clock skew, multiple fields): strict parsing + fixtures.
- Log leakage via third-party libs: scrub at the sink, not only at call sites.
- Key management on one VPS: file permissions, backup separation, rotation runbook.
- Admin support views: column projections, not `SELECT *`, plus tests.
