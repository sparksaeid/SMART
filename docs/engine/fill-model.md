# Engine fill model

This file records the P2 assumptions before simulator/portfolio work. All prices and costs are
`Decimal`.

## Market orders

- Decisions are made on a closed bar and fill at that bar's close (the mid reference).
- Buy price = close + spread/2 + adverse slippage. Sell price = close - spread/2 - adverse
  slippage.
- Commission = `commission_per_lot * remaining_quantity`.
- A partial order fills only its remaining quantity.

## Resting limit/stop orders

- Buy limit: touched when `low <= limit`; fill at `min(open, limit)` (a gap below the limit gets
  the better open price).
- Sell limit: touched when `high >= limit`; fill at `max(open, limit)`.
- Buy stop: touched when `high >= stop`; fill at `max(open, stop)` (a gap above the stop gets the
  worse open price).
- Sell stop: touched when `low <= stop`; fill at `min(open, stop)`.
- Resting fills do not add spread/slippage; the order price is assumed to already include the
  broker's executable price. This is documented as a P2 simplification.

## SL/TP inside a bar

- P2 has no lower-timeframe resolution yet. If both SL and TP are touched in one bar, **SL wins**.
- A gap through SL fills at the open, not the requested stop. A gap through TP fills at the better
  open.
- `PositionExit.at` is the bar close time until M1/lowest-timeframe resolution is added.
- Session/news gates and weekend behavior are separate P8 engine gates.

## Simulator wiring

- `Strategy.on_bar` returns `list[Intent]`; every intent is emitted and handled in order. An empty
  list emits one `Nothing` signal so the per-bar event heartbeat is preserved.
- An entry attaches the `Open` intent's SL/TP to the new position after the fill. The entry bar
  itself is not checked for an exit because the position did not exist before its close.
- From the next bar onward, `resolve_position_exit` runs before the strategy decision. An exit is
  recorded as an `ORDER` event with status `exit_stop_loss` or `exit_take_profit` and filled at the
  stop/target or the gapped open; `SL` still wins when both levels are touched.
- `ModifyPosition` updates an open position's protection only when the new stop/target is on the
  correct side of the bar close (long: stop below, target above; short mirrored). Invalid levels
  are ignored.
- `Modify` remains the order-level intent for resting orders; the simulator has no resting-order
  book yet, so it is a no-op until P5.

## Unknown live state

`Unknown` is part of the execution port for broker-backed adapters. The live runner must retain
risk and reconcile before submitting again; simulated execution never returns `Unknown`.
