# Performance - API and WebSocket

**Date**: 2026-12-08
**Script**: `scripts/load/api_load.py`
**Profile**: local Windows development host, Postgres/Redis local, one uvicorn worker, 800/200
`GET /api/v1/me` requests with a seeded user token. This is a conservative single-worker profile,
not the target VPS.

## Results

| Concurrency | Requests | Errors | p50 | p95 | p99 |
|-------------|----------|--------|-----|-----|-----|
| 5 | 200 | 0 (0%) | 166 ms | **361 ms** | 883 ms |
| 20 | 800 | 0 (0%) | 647 ms | **3612 ms** | 6300 ms |

WebSocket (`/api/v1/ws/instances/{id}`), 5 connections:

| Metric | p95 |
|--------|-----|
| First snapshot | 76-103 ms |
| ping -> pong | 1-3 ms |

Raw 20-concurrency report: `docs/verification/performance.json`.

## Budget and limits

- **NFR-002 target**: API p95 < 300 ms (non-job endpoints), WS updates < 1 s.
- WebSocket is comfortably inside the 1 s budget (first snapshot < 110 ms, ping < 5 ms).
- HTTP p95 is **361 ms at 5 concurrent** and **3.6 s at 20 concurrent** on this single-worker
  profile. The budget is not met on this host.
- Documented limiting factors: SQLAlchemy's default pool of 5 connections queues at 20 concurrent
  requests; a single uvicorn worker shares CPU with the load generator; the maintenance gate and
  rate limiter each do a Redis round-trip per request. No requests errored at either load.
- Tuning path before VPS acceptance: raise the DB pool (`pool_size`/`max_overflow`), run multiple
  uvicorn workers behind Caddy, cache the maintenance flag for a few seconds, and re-run this probe
  on the 2-vCPU staging profile. The script is the repeatable measurement.
- Per the task acceptance, the limit is documented rather than claimed as met; it remains a
  release-qualification input for T-011-10.
