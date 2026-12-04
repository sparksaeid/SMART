# Implementation Plan: Paper Trading

**Feature**: `007-paper-trading`
**Status**: Planned
**Constitution**: principles II, III, V, VII

## Runtime

- `apps/worker` runs one asyncio task per active paper instance, supervised by a runner registry.
- Quotes come from the `MarketDataProvider.stream_quotes` port; the P6 MT5 stream or a recorded
  feed can satisfy it. No broker trade gateway is constructed.
- The runner uses `LiveClock`, the same strategy/engine, `SimulatedExecution`, the same cost model,
  and the real Risk Guard when P8 lands.
- State is checkpointed after every event batch and before submitting a simulated order:
  `instance_state` (strategy state, virtual balance, positions, last processed tick, version).
- A Redis lease prevents two runners for the same instance; a stale lease expires.

## Instance lifecycle

```
stopped -> starting -> paper -> paused -> paper -> stopping -> stopped
                              -> paused_by_risk (P8)
```

- Start validates the pinned version hash, risk profile, virtual balance and account mode.
- Pause stops new entries but keeps positions; stop flattens the simulated book and records it.
- Every transition is audited and emits an event/notification.

## Data model

- `strategy_instances` (P3) gains `mode`, `virtual_balance`, `paper_started_at`, `state_blob`,
  `last_tick_at`.
- `paper_positions`/`paper_trades` reuse the trade model with `source=paper` and `instance_id`.
- `instance_events`: signal, risk decision, order, fill, pause/resume, error; user-readable text
  is generated at read time in fa/en.
- `equity_points`: source paper, partitioned by month.

## API and UI

- `POST /instances/{id}/start|pause|stop`, `GET /instances/{id}`, `/events`, `/equity`.
- WebSocket `instance:{id}` for status, positions, equity and decisions.
- Instance detail: mode/status pill, PAPER badge, equity, positions, decisions log, start/pause/
  stop, live eligibility card.
- The same positions/history components as P6; only the badge/mode differs.

## Live eligibility gate

- Backend computes `paper_days = now - paper_started_at` over actual running time (not wall time
  while stopped), checks `MIN_PAPER_DAYS`, checklist acceptance and a valid risk profile.
- API returns `eligible`, `remaining_days`, `missing_items`; the UI never guesses.
- The transition to `live` only marks eligibility; actual live start still goes through P13 gates.

## Testing

- Unit: lifecycle transitions, checkpoint/resume, paper-day math, eligibility rules.
- Integration: start -> quotes -> trade -> pause/stop; worker kill/restart; no broker calls.
- Parity: replay fixture vs. paper runner produces identical decisions/fills.
- Frontend: PAPER badge, start/pause/stop, decisions log, eligibility card, RTL.
- Security: paper runner cannot construct a trade gateway; no credentials touched.

## Risks

- Duplicate runners: Redis lease + DB version check; test two workers.
- Missed ticks/quotes gaps: document the runner policy; no fabricated fills.
- Clock drift: use the quote timestamp, not wall time, for decisions.
- State size: store only strategy state and open positions; never the full tick history.
