# P6 real demo check - passed 2026-12-07

Goal: prove T-006-07b validation and T-006-10b stream against the owner's Aron demo account
using the same isolated Wine/MT5 chain as the T-006-01 spike.

## Environment

- Clean Wine/MT5 template copied read-only from the existing stack with owner permission; no live
  config or credentials were copied.
- Wine 11.23 staging, Windows Python 3.11.9, `MetaTrader5` 5.0.6231, MT5 build 6308.
- Dedicated netns `smartp6`, Xvfb `:98`, bridge on `0.0.0.0:23456`.
- Owner demo credentials were read from a 0600 file outside git and deleted after the check.

## Results

| Check | Result |
|-------|--------|
| Login | `****3817`, `AronMarkets-Demo`, USD, balance 999.80, equity 999.80, leverage 100, trade allowed |
| Positions | `[]` (flat demo account) |
| History (7 days) | 0 deals |
| Symbol spec | `EURUSD` digits 5, contract 100000, min 0.01, max 10, step 0.01 |
| Quote | bid 1.08661 / ask 1.08663 at 2026-12-07T16:43:23Z |
| Account timestamp | 2026-12-07T16:43:23Z (server +2h offset normalized to UTC) |
| Bridge health | closed |
| Cleanup | prefix, netns/veth/iptables, Xvfb, openbox and credentials removed; `signal-trader` untouched |

## Fixes found by the real check

1. **Wine IPC patch** (`packages/brokers/src/smart_brokers/mt5/wine_patch.py`): the PyPI
   `MetaTrader5` extension deadlocks under Wine in the 12-byte `ReadFile` handshake. The vendored
   MIT patch hooks `ReadFile` and flips the status byte from initializing to ready before
   `initialize`. The bridge applies it before importing the vendor module.
2. **Vendor contract field** (`mapping.py`): MT5 exposes `trade_contract_size`, not
   `contract_size`; mapping now prefers the vendor field with a fixture fallback.
3. **Server time offset**: MT5 timestamps are broker-server time, not UTC. Mapping accepts a
   `server_utc_offset`; Aron demo was +2h, so quote/account times now align in UTC.

## Outcome

T-006-07b and T-006-10b are complete against the real demo. Positions were flat; the position
mapping is covered by the unit/fixture tests. No deployment occurred; release remains unreleased.
