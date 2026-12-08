# ADR-0007: Keyless Forex Factory weekly JSON as the v1 news source

- Status: Accepted
- Date: 2026-12-08
- Requirements: Q20, FR-090..FR-094, NFR-008

## Context

The economic-calendar feature needs a free source for high-impact events without an API key. A
keyed vendor would add onboarding, secret handling and a recurring cost before 1.0.0. The provider
must support manual sync, CSV import and an admin health view, and must fail closed around events.

## Decision

Use the keyless Forex Factory weekly JSON feed (`nfs.faireconomy.media`) behind a cached
`NewsProvider` adapter.

- Sync at most every `NEWS_SYNC_MINUTES` (default 30); serve the last stored snapshot on failure.
- Normalize to UTC with currency, impact, title and optional forecast/previous/actual.
- Keep the provider URL configurable (`NEWS_PROVIDER_URL`); an empty URL disables network sync.
- NewsGate blocks new entries around high-impact events; existing positions keep broker SL/TP.
- Admin can trigger a manual sync and import CSV; CSV import is size-capped and idempotent.
- Tests cover normalization, caching, failure behavior and the gate barrier. The network call is
  not required in CI.

## Consequences

- No vendor key or cost for 1.0.0; the feed is best-effort and not an execution-grade timestamp
  source. The gate uses a conservative window and never widens risk.
- If the feed changes or disappears, admins can import CSV and the last snapshot remains readable.
- A paid, SLA-backed provider can replace the adapter without changing the domain model.

## Alternatives considered

- Keyed vendor feed: deferred until a paid SLA is justified.
- Broker-provided calendar: not available consistently across terminals.
- Scraping HTML: brittle and not acceptable for a production gate.
