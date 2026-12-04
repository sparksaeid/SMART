# Tasks: Security and Privacy

**Feature**: `cross-cutting/security`
**Status**: Planned
**Rule**: security tests are release gates; never weaken them to pass.

### T-SEC-01 - Harden initData verification and JWT
- **Goal**: HMAC/constant-time/freshness/replay checks, short JWT, refresh via re-validation.
- **Files**: `apps/api/src/smart_api/auth/telegram.py`, `apps/api/src/smart_api/auth/jwt.py`.
- **Acceptance**: forged/old/replayed payloads fail; valid fixture passes; no client id trust.
- **Test**: `tests/security/test_initdata.py`
- **Requirements**: SEC-001, FR-002
- **Depends**: T-001-03

### T-SEC-02 - Implement and test envelope encryption
- **Goal**: AES-256-GCM envelope, AAD binding, key ids and rotation-ready storage.
- **Files**: `packages/core/src/smart_core/crypto.py`.
- **Acceptance**: round-trip works; wrong AAD fails; rotation drill decrypts old records.
- **Test**: `tests/security/test_envelope.py`
- **Requirements**: SEC-002
- **Depends**: T-001-01

### T-SEC-03 - Build and verify the secret scrubber
- **Goal**: Remove passwords/tokens/initData/JWT/keys/DB URLs from logs/errors/traces.
- **Files**: `packages/core/src/smart_core/scrub.py`, `apps/api/src/smart_api/errors.py`.
- **Acceptance**: every secret fixture is removed; request ids remain; no over-redaction of normal
  messages.
- **Test**: `tests/security/test_scrubber.py`
- **Requirements**: SEC-003
- **Depends**: T-001-01

### T-SEC-04 - Enforce tenant-scoped repositories
- **Goal**: Tenant context required; all queries scoped; IDOR matrix over the route table.
- **Files**: `apps/api/src/smart_api/repositories/base.py`, `tests/security/test_idor.py`.
- **Acceptance**: no unscoped query is possible; every endpoint rejects foreign ids.
- **Test**: `tests/security/test_idor.py`
- **Requirements**: SEC-005
- **Depends**: T-001-04

### T-SEC-05 - Add validation, error envelopes and CORS/headers
- **Goal**: Strict schemas, stable error codes, CORS allowlist, CSP/secure headers.
- **Files**: `apps/api/src/smart_api/errors.py`, `apps/api/src/smart_api/middleware/headers.py`.
- **Acceptance**: extra fields rejected; no internals leak; header scan passes.
- **Test**: `tests/integration/test_errors_headers.py`
- **Requirements**: SEC-006
- **Depends**: T-SEC-03

### T-SEC-06 - Add rate limits and lockouts
- **Goal**: Redis limits for auth/validation/jobs, 429 + Retry-After, brute-force lockout.
- **Files**: `apps/api/src/smart_api/middleware/rate_limit.py`.
- **Acceptance**: limits trigger as configured; a lockout expires; audit records attempts.
- **Test**: `tests/integration/test_rate_limit.py`
- **Requirements**: SEC-007
- **Depends**: T-001-14

### T-SEC-07 - Add gitleaks and secret hygiene
- **Goal**: Pre-commit/CI scans, `.env` handling, history check and a clean repo.
- **Files**: `.gitleaks.toml`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml`.
- **Acceptance**: a planted fake secret fails the scan; `.env` is ignored; no history leaks.
- **Test**: `scripts/check_secrets.*` + CI
- **Requirements**: SEC-008
- **Depends**: T-001-01

### T-SEC-08 - Add dependency scanning and image policy
- **Goal**: pip-audit/npm audit, pinned lockfiles, non-root minimal images.
- **Files**: `.github/workflows/ci.yml`, `docker/Dockerfile.*`.
- **Acceptance**: audits run; an accepted risk has an expiry; images run non-root.
- **Test**: CI audit jobs
- **Requirements**: SEC-009
- **Depends**: T-001-01

### T-SEC-09 - Implement the audit log
- **Goal**: Append-only, redacted audit for auth/consent/accounts/live/settings/admin.
- **Files**: `apps/api/src/smart_api/audit.py`, `migrations/versions/*_audit.py`.
- **Acceptance**: every security event creates one row; update/delete is impossible via the app.
- **Test**: `tests/integration/test_audit.py`
- **Requirements**: SEC-010
- **Depends**: T-001-13

### T-SEC-10 - Implement export and delete
- **Goal**: Async export (JSON/CSV) and deletion with credential/provider purge and a receipt.
- **Files**: `apps/api/src/smart_api/services/privacy.py`.
- **Acceptance**: export is complete/tenant-scoped; deletion purges credentials and stops terminals.
- **Test**: `tests/integration/test_privacy.py`
- **Requirements**: SEC-011
- **Depends**: T-001-12, T-006-09

### T-SEC-11 - Enforce read-only capability at the gateway
- **Goal**: Monitor gateways have no trade methods; live flag short-circuits every trade path.
- **Files**: `packages/brokers/src/smart_brokers/access.py`.
- **Acceptance**: a monitor/paper path cannot construct a trade gateway; flag-off blocks calls.
- **Test**: `tests/security/test_capability.py`
- **Requirements**: SEC-004, FR-024
- **Depends**: T-006-02

### T-SEC-12 - Add disclaimers, guarantees and regional disable
- **Goal**: Versioned disclaimers, no guaranteed-performance copy, per-region/user live disable.
- **Files**: `apps/web/src/content/disclaimers/*`, `apps/api/src/smart_api/services/live_regions.py`.
- **Acceptance**: disclaimers render before live; a disabled region/user cannot enable live.
- **Test**: `tests/integration/test_live_regions.py`
- **Requirements**: SEC-012, FR-110
- **Depends**: T-012-02

### T-SEC-13 - Run the key-rotation drill
- **Goal**: Rotate the KEK, re-wrap data keys and verify old/new credentials still work.
- **Files**: `scripts/security/rotate_kek.py`, `docs/runbooks/key-rotation.md`.
- **Acceptance**: the drill completes without data loss; rollback is documented/tested.
- **Test**: `tests/integration/test_key_rotation.py` (disposable data)
- **Requirements**: SEC-002
- **Depends**: T-SEC-02, T-006-03

### T-SEC-14 - Run the security regression and review
- **Goal**: Full security suite + independent review + accepted-risk register.
- **Files**: `docs/verification/security-review.md`, `docs/security/accepted-risks.md`.
- **Acceptance**: zero critical/high open; every accepted risk has owner/expiry; evidence linked.
- **Test**: `tests/security/*` + review checklist
- **Requirements**: SEC-001, SEC-003, SEC-005, SEC-008, SEC-009, SEC-010, SEC-011
- **Depends**: T-SEC-01, T-SEC-03, T-SEC-04, T-SEC-07, T-SEC-08, T-SEC-09, T-SEC-10, T-SEC-11, T-SEC-12, T-SEC-13
