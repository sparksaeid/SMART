# MT5 Wine spike - verification

Task: T-006-01 (TP-1). Date: 2026-12-07.
Environment: VPS `srv3619209691`, Ubuntu kernel 6.8, 2 vCPU, 3.9 GB RAM, Wine 11.23 Staging,
Xvfb, MT5 build 6308, Windows Python 3.11 with `MetaTrader5` 5.0.6231.

## Isolation

- Copied the existing clean Wine template to `/opt/smart-spike/prefix`; removed saved account and
  terminal config, signal-trader code and caches. `chown root` on the copy.
- Ran the terminal and Python bridge in a dedicated network namespace (`smartspike`) with a veth
  pair and NAT. This was required because MT5 binds the fixed IPC port `127.0.0.1:22346`; the live
  `signal-trader` terminal already owns that port. No `signal-trader` process, container, volume
  or file was edited.
- Xvfb used display `:97` (the live stack uses `:99`).
- Credentials were supplied through a 0600 file outside git and deleted after the spike.

## Checklist results

| Call | Result |
|------|--------|
| Login with Aron demo | connected, server `AronMarkets-Demo`, masked login `****3817`, USD, balance 1000.00, leverage 100, trade allowed |
| Account info | balance/equity/margin/free margin/currency/leverage returned |
| Positions | 0 before the test order |
| History | 0 deals in the previous 7 days |
| M1 rates | 10 bars; last 2026-12-07T08:34:00 open 1.08297 high 1.08300 low 1.08294 close 1.08295 volume 216 |
| Symbol specs | broker `EURUSD.`; digits 5, point 1e-05, contract 100000, min 0.01, max 10, step 0.01, spread 1-3, filling FOK |
| Demo order | buy 0.01 `EURUSD.` at 1.08299, ticket 47572437, retcode 10009 |
| Demo close | ticket 47572438, retcode 10009 |
| Shutdown | Python `shutdown`, terminal/wineserver/Xvfb stopped; isolated prefix/namespace/rules removed |
| Cleanup | `signal-trader` PIDs 594181/594304/1634686 unchanged; port 22346 still owned by its wineserver |

## Findings

- `MetaTrader5.initialize(path, login, password, server, portable=True)` took 3.5-4.1 s and
  connected on the first attempt once the server name was clean. A UTF-8 BOM in the credentials
  file initially made the server name invalid; the file is now created without a BOM and the
  credentials were removed after the spike.
- AutoTrading is off by default: `order_send` returned `10027 AutoTrading disabled by client`.
  Sending `Ctrl+E` to the terminal window enabled it; the next order succeeded. The supervisor must
  control this explicitly.
- The broker symbol is `EURUSD.` (trailing dot), not `EURUSD`; 575 symbols were visible. The
  registry mapping must resolve this before order placement.
- Filling mode is FOK (`filling_mode=1`); IOC returned `10030 Unsupported filling mode`.
- Resource use with one terminal and the Python bridge:

| Sample | Terminal RSS | Terminal CPU | Python RSS | Python CPU |
|--------|--------------|--------------|------------|------------|
| +8 s | 192,992 KB | 41.4% | 60,424 KB | 2.4% |
| +18 s | 192,944 KB | 20.7% | 60,424 KB | 1.1% |
| +29 s | 192,952 KB | 14.2% | 60,424 KB | 0.7% |
| +39 s | 193,032 KB | 11.0% | 60,424 KB | 0.5% |
| +49 s | 193,044 KB | 9.1% | - | - |
| +59 s | 193,072 KB | 7.9% | - | - |

Available RAM was 2.27 GB after one terminal plus Python, alongside `signal-trader` (about 1.4 GB
used). The default 20-terminal cap is not safe on this host; cap at 2-3 or upgrade the VPS.

## Cleanup

`/opt/smart-spike`, `/etc/netns/smartspike`, the veth/iptables rules, Xvfb `:97` and both copies
of the credentials file were removed. No project deployment or VPS stack changes occurred.
