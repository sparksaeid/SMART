# P6 real demo check - attempt 2026-12-07

Goal: run T-006-07b validation and T-006-10b stream against the owner's Aron demo account
after the P6 code path was complete.

## Environment rebuilt

- Ubuntu VPS, Wine 11.23 staging, fresh isolated `WINEPREFIX`, Xvfb `:98`, openbox.
- Windows Python 3.11.9 with `MetaTrader5` 5.0.6231 and numpy 1.26.4.
- MT5 build 6380 from the MetaQuotes installer; a read-only copy of the build 6308
  `terminal64.exe` from the existing stack was also tried (no config or credentials copied).
- Dedicated netns `smartp6` with veth/NAT, so MT5's fixed `127.0.0.1:22346` could not collide with
  the live stack. The bridge listened on `0.0.0.0:23456`.

## Results

| Check | Result |
|-------|--------|
| MT5 terminal start | worked |
| Demo login | worked manually: account masked `****3817`, server `AronMarkets-Demo`, build 6380 |
| Symbols/quotes | visible in the terminal |
| Bridge socket | listened on `23456` |
| `MetaTrader5.initialize` | failed with `-10005 IPC timeout` for no-path, directory, exe/portable and exe/non-portable variants |
| Account/positions/history via Python | not reached |
| Build 6308 exe | same IPC timeout with the fresh directory/config |
| Cleanup | prefix, netns/veth/iptables, Xvfb `:98`, openbox and the credentials file removed; `signal-trader` still owns `22346` |

## Blocker

The rebuilt environment can log the terminal in manually, but the PyPI `MetaTrader5` 5.0.6231
cannot attach to it. The spike's clean Wine template that worked was deleted after T-006-01, and
the fresh installer now delivers build 6380. We need one of:

1. the exact Aron/MT5 installer or a preserved clean terminal template from the spike, or
2. a `MetaTrader5` Python package that matches build 6380, or
3. explicit owner approval to reuse the existing stack's clean terminal template read-only
   (without its config/credentials).

No credential was written to the repository or logs; the temporary credentials file was deleted
with the rest of `/opt/smart-p6`.
