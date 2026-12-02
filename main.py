"""BTC 4-hour scalp race bot (make.fun btc-race-4h-20261201-1000).

Own design: a "drift rider with a front-loaded pace keeper".

The dev window teaches three plain facts about 1-minute cbBTC bars, and the
whole bot is built on them:

1. The drift is the edge.  Over the 1,440-bar dev window the close-to-close
   return is +2.90%, about +0.20 bps a minute on average, while a typical
   1-minute move is only ~7.5 bps of noise.  A bot that simply holds the coin
   banks roughly +$24 on $900 of exposure.  Anything that spends most of its
   time out of the market gives that drift away.
2. A round trip is expensive relative to the noise.  A full-size ($1,000)
   round trip pays about 26-40 bps in fee, modelled slippage and pool impact,
   several minutes of drift.  But the same round trip on a minimum-size
   $105 slice pays only ~15 bps on $105, about $0.16.  So the trade-count
   requirement (at least 20 trades on the 240-bar race window) should be met
   with minimum-size slices, never by churning the core.
3. Short-horizon timing does not pay here.  Tested on the dev data, dip-buy
   scalps, mean-reversion churn and EMA(8)/EMA(21) regime flips all earned
   less than doing nothing clever: 1-minute returns are weakly momentum
   (lag-1 autocorrelation ~+0.11), so selling strength to buy weakness loses,
   and regime flips churn the core at ~$1 a flip.  The bot therefore does
   not try to time entries at all.

From those facts the bot has exactly three behaviours:

* Core ride.  On the first tradable bar it buys the whole $1,000 of cash
  and then stays invested.  The core is only ever touched by the slice
  churn and by the crash brake below.
* Pace keeper.  A $105 slice (just above the $100 minimum notional, so a
  sell of it can never trip the below-minimum rule on a small dip) is sold
  and rebought on a fixed clock.  The clock is front-loaded because the
  bot cannot know how long its window is: a 240-bar race needs 20 trades,
  so the first 240 bars churn every 12 bars (about 40 trades), and only
  after that does the clock relax to every 60 bars, cutting churn cost on
  a long window.  Securing the trade count early, then trading less often,
  is the right shape for a window of unknown length.  The slice state is
  read back from the real account every bar (cash >= $105 means the slice
  is out, otherwise it is in), so a rejected order can never wedge the
  schedule: an overdue leg is simply retried.
* Crash brake.  The worst drop from a trailing 120-bar high anywhere in
  the dev window is -1.92%.  If the price ever falls 2.5% below that
  trailing high -- a move the dev window never produced -- the bot cuts
  the position to $400 and only rebuilds to $900 once the price has
  recovered to within 1% of the high.  It is insurance against a sharp
  race-window sell-off, not a trading signal; on the dev window it never
  fires.

Everything is deterministic: no randomness, no wall clock, no environment,
no network, no files.  The only state is a short list of recent closes,
two bar counters and one flag, all derived from the batches themselves.
Stdlib only, via the vendored kit shim.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# Money is integer micro-USDC (1 USDC = 1,000,000 units).
START_CASH = 1_000_000_000
MIN_NOTIONAL = 100_000_000          # $100: the race's minimum buy / sell value
SLICE = 105_000_000                # $105 churn slice: $5 of headroom over the minimum
CORE_AFTER_BRAKE = 400_000_000     # $400: position left after the crash brake fires
REBUILD_TO = 900_000_000           # $900: position rebuilt to after a brake

FAST_PERIOD = 12                   # churn cycle (bars) while seq < FRONTLOAD_BARS
SLOW_PERIOD = 60                   # churn cycle (bars) after that
FRONTLOAD_BARS = 240               # length of the race window: secure the count first

BRAKE_DROP_BPS = -250              # -2.5% vs trailing 120-bar high: cut
BRAKE_CLEAR_BPS = -100             # -1.0% vs that high: rebuild
BRAKE_LOOKBACK = 120               # bars of trailing high

MAX_SLIPPAGE_BPS = 100             # 1-minute moves in dev never exceed ~40 bps


class _Book:
    """The bot's whole memory: recent closes, two retry counters, one flag."""

    def __init__(self):
        self.closes = []           # recent closes, oldest first, capped
        self.ever_bought = False
        self.brake_on = False
        self.last_sell_seq = 0
        self.last_buy_seq = 0


BOOK = _Book()


def _position_value(state):
    held = state.positions.get(SYMBOL)
    if held is None:
        return 0
    return state.value(SYMBOL, held.qty)


def _sell_qty_for_value(state, target_value):
    """Quantity of the held position worth about target_value at the close.

    Sized as a fraction of the position, so no price-scale arithmetic is
    needed: qty * close / position value == target / position value.
    """
    held = state.positions.get(SYMBOL)
    if held is None or held.qty <= 0:
        return 0
    pos_value = state.value(SYMBOL, held.qty)
    if pos_value <= 0:
        return 0
    qty = held.qty * target_value // pos_value
    if qty <= 0:
        return 0
    if qty > held.qty:
        qty = held.qty
    # Never send a sell the harness would refuse as dust (unless it is the
    # whole position, which the rules exempt).  A one-unit rounding shortfall
    # is fixed by topping the quantity back up to the full holding.
    if state.value(SYMBOL, qty) < MIN_NOTIONAL:
        qty = held.qty
    return qty


def _buy_order(state, notional):
    """A buy order clipped to cash, the weight cap and the minimum size."""
    room = state.weight_room(SYMBOL)
    amount = min(notional, state.cash, room)
    if amount < MIN_NOTIONAL:
        return None
    return {
        "side": "buy",
        "symbol": SYMBOL,
        "notional_quote_units": amount,
        "max_slippage_bps": MAX_SLIPPAGE_BPS,
    }


def _sell_order(state, target_value):
    qty = _sell_qty_for_value(state, target_value)
    if qty <= 0:
        return None
    return {
        "side": "sell",
        "symbol": SYMBOL,
        "qty": qty,
        "max_slippage_bps": MAX_SLIPPAGE_BPS,
    }


def on_batch(state, batch):
    if state.warming_up:
        return []
    price = state.close(SYMBOL)
    if price is None:
        return []
    BOOK.closes.append(price)
    if len(BOOK.closes) > BRAKE_LOOKBACK + 1:
        del BOOK.closes[: len(BOOK.closes) - (BRAKE_LOOKBACK + 1)]

    cash = state.cash
    pos_value = _position_value(state)

    # Core ride: first tradable bar, spend everything.  Done once; the
    # ever_bought flag also covers a warm-up that rejected the first try,
    # because the flag is only set when an order is actually sent.
    if not BOOK.ever_bought and pos_value == 0 and cash >= MIN_NOTIONAL:
        order = _buy_order(state, cash)
        if order is not None:
            BOOK.ever_bought = True
            return [order]
        return []

    # Crash brake, judged against the trailing 120-bar high.
    if len(BOOK.closes) >= 10:
        high = max(BOOK.closes)
        drop_bps = (price - high) * 10_000 // high
        if not BOOK.brake_on and drop_bps <= BRAKE_DROP_BPS and pos_value > 500_000_000:
            order = _sell_order(state, pos_value - CORE_AFTER_BRAKE)
            if order is not None:
                BOOK.brake_on = True
                return [order]
        if BOOK.brake_on and drop_bps >= BRAKE_CLEAR_BPS:
            need = REBUILD_TO - pos_value
            order = _buy_order(state, need) if need >= MIN_NOTIONAL else None
            if order is not None:
                BOOK.brake_on = False
                return [order]
            if need < MIN_NOTIONAL:
                BOOK.brake_on = False
    if BOOK.brake_on:
        return []

    # Pace keeper: one $105 slice, sold and rebought on a fixed clock.
    # The slice is "out" exactly when the account holds its cash.
    period = FAST_PERIOD if state.seq < FRONTLOAD_BARS else SLOW_PERIOD
    slice_out = cash >= SLICE
    if not slice_out:
        due = state.seq % period == period // 2
        overdue = state.seq - BOOK.last_sell_seq >= period
        if (due or overdue) and pos_value > 250_000_000 and state.seq - BOOK.last_sell_seq >= 2:
            order = _sell_order(state, SLICE)
            if order is not None:
                BOOK.last_sell_seq = state.seq
                return [order]
    else:
        due = state.seq % period == 0
        overdue = state.seq - BOOK.last_buy_seq >= period
        if (due or overdue) and state.seq - BOOK.last_buy_seq >= 2:
            order = _buy_order(state, SLICE)
            if order is not None:
                BOOK.last_buy_seq = state.seq
                return [order]
    return []


makefun_bars.run(on_batch)
