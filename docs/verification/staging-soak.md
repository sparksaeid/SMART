# Staging Soak - T-011-11

**Environment**: VPS `185.110.189.121`, Compose project `smart-staging`, directory
`/home/smart/staging`, API `127.0.0.1:8081`, web `127.0.0.1:8082`, own Postgres volume.
The live `signal-trader` stack was not restarted, stopped or edited.

## Deployment

- Candidate: `f4e0481` (includes the staging Dockerfile/data-volume/CSV-coverage fixes).
- Images built on the VPS from `docker/python.Dockerfile` and `docker/web.Dockerfile`.
- Migrations ran to head `1fd8bd563c3c` on a fresh `smart-staging` database.
- `smart-staging-{db,redis,api,worker,web}` healthy; API `/healthz` and `/readyz` return 200.
- Web root returns the Mini App HTML; `/api/v1/news` without a token returns 401.

## Smoke results

| Flow | Result |
|------|--------|
| Web/API health | 200, `{"status":"ok","version":"1.0.0"}`, `{"status":"ready"}` |
| Auth | seeded staging admin, JWT accepted by `/admin/*` and `/instances` |
| Admin health | 200; 1 user, 0 active instances, queue depth 0 |
| Admin flags | 200; live off, risk caps 2/10/10 |
| Strategy catalog | Smart 1.0.0 published in staging with the real params schema |
| CSV import | 200; 96 EURUSD M15 candles, provenance written, coverage manifest updated automatically |
| Coverage | 200; covered=true for 2026-12-01..02 with a data version |
| Backtest | 202 queued; run `01a259a4-b8b7-79a9-b266-570315ff6ad0` reached `done` with 96 bars |
| News CSV | 200; 2 events imported, `/news` returns them |
| News provider | 429 rate limit from the public Forex Factory feed; CSV fallback works |
| Paper start | 503 `broker_unavailable` because `MT5_DATA_*` is not configured yet |
| Monitor | not run; needs a real MT5 account/terminal |

## Remaining before the tag

1. Provide a clean Wine/MT5 terminal template (or an installer) for Smart under `/home/smart` and
   set `MT5_DATA_TERMINAL_PATH`; the Aron demo login/password/server are already in
   `/home/smart/staging/staging.env`.
2. Start a paper instance, observe at least one checkpoint/equity tick, then test emergency flatten.
3. Run a monitor account snapshot and admin data re-sync against the terminal.
4. Run the manual screen-reader and Telegram-webview checklist.
5. Soak for the agreed window (target 24 h) with no critical errors; record the final digest.

## Notes

- The staging DB is disposable. The seeded admin `telegram_id=999001` is staging-only and must not
  be used in production.
- The public Forex Factory feed returned `429` from the VPS after repeated probes; the provider
  degrades to the last snapshot and CSV import remains the fallback. Do not hammer the feed.
- The `signal-trader` containers remained up with their original start time throughout.
