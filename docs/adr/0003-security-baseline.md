# ADR-0003: Security baseline for identity, credentials and tenants

- Status: Accepted
- Date: 2026-12-04
- Requirements: SEC-001..SEC-012; SRS 20

## Context

The product authenticates Telegram users, stores MT5 credentials for other people's accounts and
serves financial data from a public Mini App. A mistake is a direct financial and privacy loss.

## Decision

1. **Identity:** verify Telegram `initData` on the server with HMAC-SHA256 using a key derived
   from the bot token, constant-time comparison, `auth_date` freshness (24 h max) and a replay
   guard. Issue a 15-minute JWT; refresh by re-validating `initData`. Never trust a client user id.
2. **Credentials:** envelope encryption with AES-256-GCM. A per-record data key is wrapped by a
   KEK loaded from the environment/secret file, never stored in the database. Ciphertext,
   nonce, key id and version are stored; plaintext exists only in the connecting process.
3. **Tenancy:** every user-owned table has `user_id`; repositories require a tenant context and
   every query is scoped. An IDOR test suite attempts cross-tenant access on every endpoint.
4. **Read-only default:** gateways are constructed with `access_level`; monitor gateways do not
   expose trade methods. Live needs the flag, trade credentials, consent and Risk Guard.
5. **Secrets:** a central scrubber removes tokens, passwords, `initData`, JWTs, keys and database
   URLs from logs/errors. Gitleaks runs in pre-commit and CI. `.env` is ignored; only
   `.env.example` is committed.
6. **Input/output:** Pydantic/Zod validation at every boundary, consistent error envelopes with
   request ids, CORS locked to the Mini App origin, security headers at Caddy, rate limits.
7. **Audit:** login, account add/remove, consent, live enable/disable, settings changes and admin
   actions are append-only and redacted.

## Consequences

- Auth and credential code are security-critical and require dedicated tests before UI work.
- Key rotation needs a documented, tested procedure (P11) with key ids in ciphertext records.
- A KMS/Vault can replace the file-based KEK without changing the data format.

## Alternatives considered

- Plaintext or reversible-hash credentials: rejected.
- Trusting client `initData` fields: rejected.
- A single shared database role without tenant scoping: rejected; defense in depth is required.
