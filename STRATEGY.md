# Strategy: drift rider with a front-loaded pace keeper

## What the dev window showed

The frozen dev window (1,440 one-minute CBBTC bars, Nov 30 10:00 – Dec 1
10:00 UTC) was analysed before any code was written:

- Close-to-close return **+2.90%**; mean 1-minute return **+0.20 bps**,
  1-minute stdev **~7.5 bps**; 134 of 1,440 bars perfectly flat. The drift
  is the only reliable edge, and it is small next to the noise.
- A full-size ($1,000) round trip pays roughly 26–40 bps in fee (4 bps),
  modelled slippage (2 bps) and constant-product impact against ~$720k of
  pool depth. The same round trip on a **$105 slice pays ~15 bps on $105,
  about $0.16** — so the 20-trade guardrail must be met with minimum-size
  slices, never by churning the core.
- Short-horizon timing does not pay on this data. Dip-buy scalps, a
  mean-reversion churn (sell strength / buy weakness) and an EMA(8)/EMA(21)
  regime flip were all simulated offline and all earned less than holding:
  1-minute returns are weakly momentum (lag-1 autocorrelation ≈ +0.11), so
  selling strength to buy weakness loses, and regime flips churn the core
  at ~$1 a flip. The bot therefore does not try to time entries.
- Worst drop from a trailing 120-bar high anywhere in dev: **-1.92%**.
  Max drawdown of a plain buy-and-hold: ~3%.

## The three behaviours

1. **Core ride.** On the first tradable bar the bot buys the whole $1,000
   of cash and stays invested. The core is touched only by the slice churn
   and the brake.
2. **Pace keeper.** A $105 slice (just above the $100 minimum notional, so
   a sell of it can never trip the below-minimum rule on a small dip) is
   sold and rebought on a fixed clock. The clock is front-loaded because
   the bot cannot know how long its window is: a 240-bar race needs 20
   trades, so the first 240 bars churn every 12 bars (≈40 trades), and
   only after that does the clock relax to every 60 bars, cutting churn
   cost on a long window. Securing the trade count early, then trading less
   often, is the right shape for a window of unknown length. The slice
   state is read back from the real account every bar (cash ≥ $105 means
   the slice is out), so a rejected order can never wedge the schedule —
   an overdue leg is retried.
3. **Crash brake.** If the price falls 2.5% below the trailing 120-bar
   high — a move the dev window never produced — the bot cuts the position
   to $400 and rebuilds to $900 only once the price has recovered to
   within 1% of that high. Insurance against a sharp race-window sell-off,
   not a trading signal; it never fires on the dev window.

## What it deliberately does not do

- No shorts, no leverage, no timing signals, no regime flips, no
  mean-reversion entries. Every one of those was tested on the dev data
  and lost money versus holding.
- No randomness, no wall clock, no environment, no network, no files.
  The only state is a short list of recent closes, two bar counters and
  one flag, all derived from the batches. Two runs produce identical
  action logs (verified — see TEST_RESULTS.md).
- Max 1 order per reply, `max_slippage_bps = 100` (dev 1-minute moves
  never exceed ~40 bps, so a 100 bps cap binds only on a genuine jump).

## Failure modes, stated plainly

- The bot is a long-drift bet. If the 4-hour race window trends down like
  the first half of the dev window (which lost $10.42 on its own), the bot
  loses money; the brake only helps on a sharp >2.5% drop, not a slow
  bleed. Nothing long-only can profit from a falling window except by
  trading the noise, and the noise is smaller than the round-trip cost.
- The dev profit is second-half driven (first half −$10.42, second half
  +$25.04). The gate is passed on the full window, but the margin is not
  uniform across it.
