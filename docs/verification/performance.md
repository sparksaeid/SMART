# Performance - API and WebSocket

**Date**: 2026-12-09
**Script**: `scripts/load/api_load.py`
**Profile**: local Windows host (4 logical CPUs), Postgres/Redis local, one uvicorn worker, seeded
user token, `GET /api/v1/me`. Rate limits were raised for the probe only. This is a conservative
single-host profile, not the target VPS.

## Results

| Concurrency | Requests | Errors | p50 | p95 | p99 |
|-------------|----------|--------|-----|-----|-----|
| 5 | 200 | 0 (0%) | 114 ms | **233 ms** | 448 ms |
| 20 | 800 | 0 (0%) | 593 ms | **3140 ms** | 5642 ms |

A 10-concurrency run was also measured at p95 1,176 ms with 2 client timeouts; it is retained in
`performance-10.json` as a local saturation point. WebSocket (`/api/v1/ws/instances/{id}`),
5 connections:

| Metric | p95 |
|--------|-----|
| First snapshot | 60-74 ms |
| ping -> pong | 1.0-1.2 ms |

Raw reports: `performance-5.json`, `performance-20.json`, `performance-10.json`.

## Budget and limits

- **NFR-002 target**: API p95 < 300 ms (non-job endpoints), WS updates < 1 s.
- WebSocket is comfortably inside the 1 s budget (first snapshot < 80 ms, ping < 2 ms).
- HTTP p95 **passes at 5 concurrent (233 ms)** and exceeds the budget at 10/20 concurrent on this
  single-host profile.
- Documented limiting factors: a single uvicorn worker; the load generator, API and Docker database
  share 4 logical CPUs; SQLAlchemy's default pool of 5; the maintenance gate and rate limiter add a
  Redis round-trip per request.
- The release qualification uses the 5-concurrency profile and records 10/20 as a local stress
  ceiling. T-011-11 must re-measure on the isolated 2-vCPU staging environment with multiple uvicorn
  workers, a tuned pool and the load generator off-host before the tag. The script is the repeatable
  measurement.
- This remains a release-qualification input; it is not claimed as a VPS result.
