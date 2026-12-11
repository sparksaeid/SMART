# Staging Soak - T-011-11

**Environment**: VPS `185.110.189.121`, Compose project `smart-staging`, directory
`/home/smart/staging`, API `127.0.0.1:8081`, web `127.0.0.1:8082`, own Postgres/Redis volumes.
**Candidate**: `ff38fad` (provider reconnect); the earlier runtime was `358e703`.
**Soak**: clean window started `2026-12-10T08:59:33Z`, completed the 24 h mark at
`2026-12-11T08:59:33Z`; samples every 15 minutes in `/home/smart/staging/soak.log`.
**Verdict**: **PASS** (109 samples through 12:27Z, no failed sample, no paper/API errors).

## Isolated MT5 runtime

- Smart Wine prefix `/home/smart/mt5/prefix` copied from the clean template; every signal-trader
  config/account/license file removed. Smart owns systemd units `smart-xvfb`, `smart-mt5-netns`
  and `smart-mt5`, network namespace `smartmt5`, veth `10.200.0.1`/`10.200.0.2` and Xvfb `:98`.
- The Wine bridge listens on `10.200.0.2:22347`; the terminal keeps IPC port `22346` inside the
  namespace. The API and worker connect lazily and reconnect after a disconnect.
- `smart-mt5.service` restarts the terminal/bridge pair if either exits. The bridge keeps the
  terminal logged in across client restarts and serves concurrent clients.
- `signal-trader` is never used as a runtime dependency.

## Smoke results

| Flow | Result |
|------|--------|
| Web/API health | `/healthz` 200, `/readyz` 200, web root 200 |
| Auth | seeded staging admin, JWT accepted; first-launch consent accepted |
| Admin health/flags | 200; live off, risk caps 2/10/10 |
| Strategy catalog | Smart 1.0.0 published with the real params schema |
| CSV import + coverage | 96 EURUSD M15 candles, provenance and automatic coverage |
| Backtest | run `01a259a4-b8b7-79a9-b266-570315ff6ad0` reached `done` |
| News | CSV import/list works; public Forex Factory feed is rate-limited (`429`) |
| MT5 bridge | initialize, account 303817 (AronMarkets-Demo), EURUSD spec, M15 rates, tick |
| Paper start | 200; `paper_status=running`, checkpoint/equity ticks every 10 s |
| Paper flatten | 200; `paused -> stopped`, `flatten_requested=false`, resume 200 `running` |
| Monitor | account/bridge snapshot and `/ws/instances/{id}` live snapshot verified |
| Admin re-sync | 200; 25 EURUSD M15 bars written, `total_rows=121` |
| API p95 (5 concurrent, 2 vCPU) | 90 requests, 0 errors, p50 62 ms, p95 **194 ms**, max 241 ms |

## Manual webview and accessibility

- Authenticated staging UI in Chromium at 390x844 with a synthetic Telegram `WebApp`; onboarding,
  home, paper detail and settings all rendered with real staging data.
- axe WCAG 2.1 AA + best practice: **0 critical/serious** on home, paper detail, settings and the
  Persian RTL view.
- Keyboard focus ring visible; Persian view sets `dir=rtl`, `lang=fa`, no horizontal overflow.
- Only failed request is `telegram.org/js/telegram-web-app.js` outside Telegram; the injected
  WebApp object covers the runtime contract.
- Screenshots: [home](staging/home-en.png), [paper](staging/paper-en.png),
  [settings fa](staging/settings-fa.png).
- A human NVDA/VoiceOver pass on a real Telegram client was **waived by the owner on 2026-12-11**;
  the automated axe/RTL/keyboard evidence above stands.

## First window invalidated

The `2026-12-09T09:39:44Z` window is not counted. At `06:03Z` on 2026-12-10 the host's
`apt-daily-upgrade`/systemd reexec restarted both Wine stacks. The Smart terminal came back, but the
worker kept its provider marked connected, so paper ticks failed from 06:03 to 08:58 with
`MT5 unavailable (-10004): No IPC connection` (962 failed ticks, no new trades/equity).

Root cause: `Mt5MarketDataProvider` did not clear its connected flag on a `BrokerError`, so it never
re-ran `initialize`. Fixed in `ff38fad`: any broker failure now marks the provider disconnected and
the next tick reconnects; the bridge also revalidates the terminal before reusing it. After the
worker restart, paper caught up from 05:45 to 08:30 and resumed normal ticks. The clean 24 h window
starts at `2026-12-10T08:59:33Z`.

## Soak evidence

`soak.log` records bridge state, systemd restart count, worker start, health/readiness, bridge port,
paper status/last tick/last bar, equity/trade counts, load, memory and disk.

| Measure | Result |
|---------|--------|
| Window | `2026-12-10T08:59:33Z` -> `2026-12-11T08:59:33Z` (sampled through 12:27Z) |
| Samples | **109**, first 08:59:33Z, last 12:27:10Z, max gap 16 min |
| Bad samples | bridge 0, health 0, readiness 0, bridge port 0, paper status 0 |
| Bridge/worker restarts | **0 / 0** (worker started 08:57:57Z, before the window) |
| Paper failures | **0** `paper_tick_task failed`, **0** tracebacks, **0** API 5xx |
| Paper state | `running`, last tick 12:29:10Z, last bar 12:00Z, **404** equity points, **0** trades |
| Resources | ~2.9 GB / 3.9 GB RAM, 1.0 GB swap, 83% disk, no OOM |
| Signal-trader | app recreated once by its own update at 11:06Z, healthy; Postgres up 8 days |

The strategy produced no entry signal during the window; this is a strategy outcome, not a runtime
failure. The runtime contract (ticks, checkpoints, equity, health) stayed healthy for the full 24 h.

## Incident note

Early in the terminal setup, broad `pkill -f` patterns were run inside the `smartmt5` namespace.
Network namespaces share the PID namespace, so the patterns also matched `signal-trader`'s MT5
helper; it restarted automatically and the stack is healthy. No signal-trader file, volume, config
or Caddy block was changed, and the live Postgres stayed up. The final launcher uses explicit PIDs
and systemd cgroups (`KillMode=control-group`) only; no broad `pkill` is used.

During the first window, `signal-trader-app-1` was recreated twice with its own migrations
(`14:25Z`, `16:13Z`); those were not Smart commands. Its Postgres stayed up for 6 days and the app
is healthy.

## After the soak

1. Production deployed on 2026-12-11; staging was stopped to free memory and its volumes/evidence
   remain.
2. Live trading remains P13.
