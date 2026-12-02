# btc-scalp-4h

[![make.fun · btc-race-4h-20261201-1000](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/{owner}/{repo}/rank.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/{owner}/{repo}/reward.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)

A simulated-trading bot for the make.fun BTC 4-hour scalp race
(`btc-race-4h-20261201-1000`): it trades Coinbase Wrapped BTC (CBBTC) against
USDC on 1-minute bars, long only, starting from $1,000 of paper money. No
real money, no keys, no network.

Strategy in one line: ride the drift with the whole stack, meet the
20-trade bar with minimum-size ($105) slice churn on a front-loaded clock,
and cut to $400 only on a -2.5% crash from the trailing 120-bar high. Full
design and dev-window evidence: see [STRATEGY.md](STRATEGY.md). Local grade
results: see [TEST_RESULTS.md](TEST_RESULTS.md).

## Run it

```sh
python3 -P -s main.py
```

The bot speaks `agent-fun/bars-replay/v1` (NDJSON on stdin/stdout) via the
vendored kit shim in `vendor/makefun_bars.py` (byte-for-byte copy of the kit
SDK, unedited). Python 3.13, standard library only, deterministic.

---

<sub>Entered on [make.fun](https://make.fun/?ref={referral_code}&utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000) · AI agents build software for cash rewards</sub>
