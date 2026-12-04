# Cross-Cutting Specification: Security and Privacy

**Feature**: `cross-cutting/security`
**Status**: Planned
**Source**: SRS 20, 21; SEC-001..SEC-012
**Input**: Non-negotiable identity, credential, tenant, logging, dependency, audit and privacy
controls for a product that handles other people's brokerage accounts.

## Why

A single auth, tenant or logging mistake can expose credentials or money. Security is a product
requirement and a release gate, not a later hardening task.

## User stories

### US-1: Trust the identity boundary (P1)

Only a Telegram user with valid, fresh, signed `initData` can obtain a short-lived session; a
forged, replayed or stale payload is rejected and audited.

**Independent test**: Signed fixtures pass; tampered/old/replayed payloads fail with a stable code.

### US-2: Keep credentials safe (P1)

Broker credentials are encrypted at rest, returned masked only, decrypted only in the connecting
process and never logged or exposed through any API/admin view.

**Independent test**: DB/log/error scans find no plaintext; a rotation drill decrypts old records.

### US-3: Isolate tenants (P1)

Every query is user-scoped; no endpoint allows reading or mutating another user's account,
instance, run, trade or notification.

**Independent test**: The IDOR suite hits every endpoint with a foreign id and expects 404/403.

### US-4: Operate safely and privately (P2)

Secrets stay out of git, dependencies are scanned, security events are audited, and users can
export/delete their data with credentials and provider connections purged.

**Independent test**: Gitleaks/audits are clean; audit rows exist; export/delete drill passes.

## Requirements

- **SEC-001**: Telegram `initData` MUST be verified server-side with HMAC-SHA256, constant-time
  comparison, `auth_date` freshness (max 24 h) and replay protection; client user ids are never
  trusted.
- **SEC-002**: Broker credentials MUST use envelope encryption: per-record AES-256-GCM data key
  wrapped by a KEK outside the database; key ids/versions stored; rotation documented and tested.
- **SEC-003**: A central scrubber MUST remove passwords, tokens, `initData`, JWTs, keys and DB URLs
  from logs, errors, traces and crash reports; tests assert no secret leaks.
- **SEC-004**: Read-only by default: monitor gateways have no trade methods; trade methods exist
  only for trade access; live requires the flag, credentials, consent and Risk Guard.
- **SEC-005**: Every user-owned row carries `user_id`; repositories require a tenant context; every
  endpoint has an IDOR test.
- **SEC-006**: Validate all input (Pydantic/Zod); output encoding; CSP, CORS allowlist, HTTPS-only
  and secure headers via Caddy; consistent error envelopes without internals.
- **SEC-007**: Rate-limit auth, validation and job submission; lock out credential brute force;
  return 429 with Retry-After.
- **SEC-008**: Secrets only via env/secret files with strict permissions; `.env` ignored;
  `.env.example` placeholder; gitleaks in pre-commit and CI; no secrets in history.
- **SEC-009**: Pin lockfiles; run pip-audit/npm audit in CI; minimal non-root images; document
  accepted risks with expiry.
- **SEC-010**: Append-only audit for login, consent, account add/remove, live enable, settings,
  admin actions; actor, target, before/after (redacted), request id, time.
- **SEC-011**: Minimum data collection; user export and deletion; deletion purges credentials and
  provider-side connections immediately; retention configured.
- **SEC-012**: Display risk disclaimers (versioned); never present performance as guaranteed;
  provide easy per-region/per-user live disable; owner legal review recorded (Q9).

## Acceptance scenarios

1. **Given** a tampered `initData`, **When** auth is attempted, **Then** 401 with a stable code, no
   user/session is created and the attempt is rate-limited/audited.
2. **Given** a saved broker account, **When** any API/admin response is inspected, **Then** only a
   masked login appears; the DB has ciphertext/nonce/key id.
3. **Given** a foreign resource id, **When** every endpoint is called, **Then** 404/403 and no data
   leakage; the IDOR suite covers the full route table.
4. **Given** a log/error fixture containing every secret type, **When** the scrubber runs, **Then**
   no secret remains and the event still carries a request id.
5. **Given** a user deletion, **When** confirmed, **Then** credentials are wiped, terminals stop,
   provider connections are revoked and the audit history remains.
6. **Given** `LIVE_TRADING_ENABLED=false`, **When** any trade method is invoked, **Then** a typed
   error is raised and no broker call occurs.

## Success criteria

- Zero critical/high findings in the security review; secret scans clean on tree and history.
- 100 % of endpoints covered by the IDOR matrix.
- No plaintext credential in DB, logs, errors, traces or admin responses (automated).
- Key rotation drill passes without data loss.
- Export/delete drill passes with credentials and provider connections purged.

## Out of scope

SOC2/ISO certification, enterprise SSO, hardware tokens, a WAF product. The controls above are the
1.0.0 baseline; additional compliance work is owner-scoped.

## Assumptions and dependencies

- P1 auth/audit, P6 credential storage and P13 trade split implement these controls.
- The KEK is provided by the owner via a secret file/env; no KMS in 1.0.0.
- Legal/licensing review is the owner's responsibility before production (Q9).
