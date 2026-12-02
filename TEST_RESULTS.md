# Test results

Local grading only — no submission, no GitHub push, no wallet, no keypair.
Command (from the kit directory):

```sh
NODE_USE_ENV_PROXY=1 node cli/makefun.mjs grade-local --kit . \
  --bot ~/workspace/make-fun-trading-bots/btc-scalp-4h --driver process --json
```

Environment note: this machine has no Python 3.13 and no Docker, so the
process driver was pointed at a `python3.13` shim that is Python 3.12.3
(`ln -s /usr/bin/python3.12 /tmp/py313/python3.13`). The bot is stdlib-only
and uses no 3.13-specific syntax; the real grader runs pinned Python 3.13.17.
The grader itself noted only a Node version difference (local v24.22.1 vs
server v26.13.1), which it says moves `result_sha256`, not the score.

## Official grade-local, dev window (1,440 bars, Nov 30 10:00 – Dec 1 10:00 UTC)

Two runs, back to back:

| Metric | Run 1 | Run 2 |
|---|---|---|
| Net PnL | **+$14.63** (14,625,844 micro-USDC) | +$14.63 (identical) |
| Return | +1.4626% | +1.4626% |
| Max drawdown | 3.10% (limit 25%) | 3.10% |
| Trades | 80 (min 20) | 80 |
| Rejected orders | 0 | 0 |
| Fees paid | $4.08 | $4.08 |
| Net PnL at 2x fees | **+$10.50** | +$10.50 |
| Sharpe (per-bar) | 0.0159 | 0.0159 |
| Exposure | 85.9% | 85.9% |
| Compliant (trades / drawdown) | true / true | true / true |
| Dev gate (net PnL > $0) | **PASS** | **PASS** |
| `action_log_sha256` | `dfa94144db61b18cf1be5f7e47063d7fbe2aab55d5e1504c634df3615d01dc4a` | identical |
| `result_sha256` | `544100ef890bac806a5f0eb971038e86c1dd2ac3ff12bb47e838d81605447e8f` | identical |

Determinism: **confirmed** — both runs produced byte-identical action logs
and result hashes.

## Robustness (from the grade's own per-hour blocks, same run)

| Slice | Net PnL |
|---|---|
| First half, hours 0–11 | −$10.42 |
| Second half, hours 12–23 | +$25.04 |
| First 4 hours (race-length proxy) | −$6.02 |
| Last 4 hours | +$5.22 |

Honest reading: the dev profit is entirely second-half driven. The first
half of the dev window fell slightly (−0.44% close-to-close) and the bot
lost money there, as any long-only bot would; the second half rallied
+3.35% and the bot captured it. A race window that looks like the dev
window's first 4 hours would lose ~$6. The 2x-fee figure stays positive
(+$10.50), so the result is not fee-fragile.

## Offline variants tested before settling (own simulator, same bars)

Simulated fills at next bar's open with 4 bps fee + 2 bps slippage +
constant-product impact vs bar open depth. These are approximations — the
grade-local numbers above are authoritative.

| Variant | Dev PnL | Trades |
|---|---|---|
| Buy-and-hold $900 (reference) | +$23.86 | 1 |
| Core + fixed churn $100 / 60 bars | +$19.56 | 48 |
| Core + fixed churn $100 / 20 bars | +$11.24 | 144 |
| Core + fixed churn $100 / 12 bars | +$6.44 | 240 |
| EMA(8)/EMA(21) core 900/400 | −$3.67 | 135 |
| Mean-reversion slice churn / 12 bars | −$26.49 | 391 |
| **As built: front-load 12 → 60, $105 slice** | **+$16.44 (sim) / +$14.63 (grader)** | **79 (sim) / 80 (grader)** |
| As built, but DCA entry 500+500 @ 60 bars | +$13.89 | 80 |
| As built, but entry delayed 12 bars | +$0.64 | 78 |

The front-loaded schedule was chosen because a constant fast clock throws
away ~$10 of dev PnL to churn, while a constant slow clock cannot reach 20
trades inside a 240-bar race window; front-loading secures ≈40 trades in
the first 240 bars and then relaxes. The crash brake never fired in any
dev run (worst trailing-high drop −1.92% vs the −2.5% trigger).

## Compliance checklist vs the rules

- [x] `main.py` at repo root, Python 3.13, stdlib only; `vendor/makefun_bars.py`
      is a byte-for-byte copy of the kit SDK (verified with `cmp`), unedited.
- [x] Protocol `agent-fun/bars-replay/v1`: exactly one reply per batch via
      the shim; max 1 order per reply (cap 16); `max_slippage_bps = 100`.
- [x] Long only, no shorts/leverage; cash never below 0; max 1 open
      position; buys ≤ 100% of equity.
- [x] Every buy ≥ $100 ($105 slice; $1,000 initial); every sell ≥ $100 of
      value at the latest close (sized $105, topped up to the full holding
      if rounding would undershoot).
- [x] Dev net PnL +$14.63 > $0 — dev gate passes.
- [x] 80 trades on dev; pace schedule yields ≈40 trades inside any first
      240 bars, above the 20-trade race guardrail with margin.
- [x] Max drawdown 3.10% ≤ 25%.
- [x] Deterministic: identical `action_log_sha256` across two grade-local runs.
- [x] No network, no wall clock, no environment reads, no files outside the repo.
- [x] Original strategy and code, written for this race; baselines were read
      only to learn SDK usage. No baseline code or strategy copied.
- [x] MIT LICENSE; README.md follows the requirements-JSON readme template
      (badges, description, run block, make.fun footer).

## Gaps before submission (parent's job, not this build)

- GitHub repo must be created **at or after the competition opened**
  (Dec 1 10:00 UTC) and the code pushed there; do NOT submit, push, or
  create anything from this task.
- Transcript bundle for the build sessions (the gate checks authorship /
  coverage; this subagent session's transcripts need bundling by the parent).
- Wallet / sign-in for the submission (entry is free; prize, if any, is
  claimed in USDC on Solana).
- Entries close **Dec 2 2026 10:00 UTC (18:00 CST today)**; race runs
  10:15–14:15 UTC.
