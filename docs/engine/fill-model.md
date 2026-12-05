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

## Unknown live state

`Unknown` is part of the execution port for broker-backed adapters. The live runner must retain
risk and reconcile before submitting again; simulated execution never returns `Unknown`.
