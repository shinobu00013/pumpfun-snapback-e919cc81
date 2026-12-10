"""Snapback-breakout paper-trading bot for the Pump.fun 6h replay.

Idea: most new bonding-curve coins fade within minutes, but the ones real
buyers keep pushing run hard. This bot only steps in once a coin has *proved*
demand — price at least 10% above its creation price, still sitting within 3%
of its own running high, with a handful of trades behind it — and it never
chases a coin that already ran more than 50% from creation. Every position is
small (0.10 SOL tranches, at most 0.30 SOL per coin, at most 5 coins at once),
exits are staged (half off at +18%, the rest rides to +40% under an 8%
trailing stop), losses are cut hard at -10%, and anything still held after
about 48 minutes is sold whether it moved or not. That keeps turnover high
enough to clear the 20-coin round-trip guardrail while no single coin can
hurt the book.

Deterministic: no clock, no environment reads, no unseeded randomness. All
state is derived from the harness batches in arrival order.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bot

LAMPORTS_PER_SOL = makefun_bot.LAMPORTS_PER_SOL

# --- sizing -----------------------------------------------------------------
TRANCHE_LAMPORTS = 100_000_000          # 0.10 SOL per buy tranche
MAX_COST_PER_MINT = 300_000_000        # 0.30 SOL total per coin
MIN_TRANCHE_LAMPORTS = 20_000_000      # 0.02 SOL; below this a fill is noise
MAX_OPEN = 5

# --- entry filters -----------------------------------------------------------
MIN_RISE_BPS = 1_000                   # +10% above creation price
MAX_RISE_BPS = 5_000                   # never chase past +50% from creation
NEAR_HIGH_BPS = 300                    # within 3% of the coin's running high
MIN_TRADES = 6
MIN_AGE_SLOTS = 20
MAX_AGE_SLOTS = 7_200                  # ~48 min; only fresh coins
MAX_IDLE_SLOTS = 600                   # must have traded in the last ~4 min
REBUY_COOLDOWN_SLOTS = 600

# --- exits -------------------------------------------------------------------
TP_HALF_BPS = 1_800                    # +18%: sell half
TP_FULL_BPS = 4_000                    # +40%: sell the rest
STOP_BPS = 1_000                       # -10%: cut the whole position
TRAIL_BPS = 800                        # 8% trailing stop once up >= 10%
TRAIL_ARM_BPS = 1_000                  # trailing stop arms at +10%
MAX_HOLD_SLOTS = 7_200                 # ~48 min time stop

BUY_SLIPPAGE_BPS = 500
SELL_SLIPPAGE_BPS = 500
MAX_ORDERS = 16


def price_of(curve):
    """Quote lamports per token from virtual reserves (float; ratios only)."""
    if curve.virtual_token_reserves <= 0:
        return 0.0
    return curve.virtual_quote_reserves / curve.virtual_token_reserves


class SnapbackBot:
    def __init__(self):
        # mint -> creation price (first price ever seen for the coin)
        self.birth_price = {}
        # mint -> slot of creation / first sighting
        self.birth_slot = {}
        # mint -> running high price since creation
        self.high_price = {}
        # mint -> last slot with any activity (event or mark)
        self.last_active = {}
        # mint -> slot we last sold it (rebuy cooldown)
        self.last_sold = {}
        # mint -> highest price seen while we held it
        self.held_high = {}
        # mint -> True once the +18% half-sell has happened
        self.half_sold = {}
        # mint -> slot we first held it
        self.hold_since = {}

    # -- bookkeeping ---------------------------------------------------------
    def note_activity(self, mint, slot, px):
        if mint not in self.birth_price:
            self.birth_price[mint] = px
            self.birth_slot[mint] = slot
            self.high_price[mint] = px
        elif px > self.high_price[mint]:
            self.high_price[mint] = px
        self.last_active[mint] = slot

    def prune(self, slot):
        """Drop coins too old to ever trade again (bounded memory)."""
        stale = [
            m
            for m, born in self.birth_slot.items()
            if slot - born > MAX_AGE_SLOTS and m not in self.hold_since
        ]
        for m in stale:
            self.birth_price.pop(m, None)
            self.birth_slot.pop(m, None)
            self.high_price.pop(m, None)
            self.last_active.pop(m, None)

    # -- exits ---------------------------------------------------------------
    def exit_orders(self, state):
        orders = []
        slot = state.slot
        for mint, holding in list(state.positions.items()):
            curve = state.curves.get(mint)
            if curve is None or curve.complete or holding.token_amount <= 0:
                continue
            px = price_of(curve)
            if px <= 0:
                continue
            entry_px = holding.cost_lamports / holding.token_amount
            if entry_px <= 0:
                continue
            if mint not in self.hold_since:
                self.hold_since[mint] = slot
                self.held_high[mint] = px
                self.half_sold[mint] = False
            if px > self.held_high[mint]:
                self.held_high[mint] = px

            sell_all = False
            sell_half = False
            if px >= entry_px * (1 + TP_FULL_BPS / 10_000):
                sell_all = True
            elif px <= entry_px * (1 - STOP_BPS / 10_000):
                sell_all = True
            elif slot - self.hold_since[mint] > MAX_HOLD_SLOTS:
                sell_all = True
            elif (
                self.held_high[mint] >= entry_px * (1 + TRAIL_ARM_BPS / 10_000)
                and px <= self.held_high[mint] * (1 - TRAIL_BPS / 10_000)
            ):
                sell_all = True
            elif (
                not self.half_sold[mint]
                and px >= entry_px * (1 + TP_HALF_BPS / 10_000)
            ):
                sell_half = True

            if sell_all:
                orders.append(
                    {
                        "side": "sell",
                        "mint": mint,
                        "token_amount": holding.token_amount,
                        "max_slippage_bps": SELL_SLIPPAGE_BPS,
                    }
                )
                self.last_sold[mint] = slot
                self.hold_since.pop(mint, None)
                self.held_high.pop(mint, None)
                self.half_sold.pop(mint, None)
            elif sell_half:
                half = holding.token_amount // 2
                if half > 0:
                    orders.append(
                        {
                            "side": "sell",
                            "mint": mint,
                            "token_amount": half,
                            "max_slippage_bps": SELL_SLIPPAGE_BPS,
                        }
                    )
                    self.half_sold[mint] = True
        return orders

    # -- entries -------------------------------------------------------------
    def entry_orders(self, state, orders_so_far):
        orders = []
        slot = state.slot
        if state.committed_position_count() >= MAX_OPEN:
            return orders
        free_cash = state.free_cash_lamports()
        for mint, curve in state.curves.items():
            if len(orders) + orders_so_far >= MAX_ORDERS:
                break
            if curve.complete:
                continue
            if mint in state.positions:
                held_cost = state.positions[mint].cost_lamports
                if held_cost >= MAX_COST_PER_MINT:
                    continue
            else:
                held_cost = 0
                if any(
                    p.order["side"] == "buy" and p.order["mint"] == mint
                    for p in state.pending.values()
                ):
                    continue
            born = self.birth_slot.get(mint)
            if born is None:
                continue
            age = slot - born
            if age < MIN_AGE_SLOTS or age > MAX_AGE_SLOTS:
                continue
            if slot - self.last_active.get(mint, born) > MAX_IDLE_SLOTS:
                continue
            if slot - self.last_sold.get(mint, -10**18) < REBUY_COOLDOWN_SLOTS:
                continue
            if curve.trades < MIN_TRADES:
                continue
            px = price_of(curve)
            p0 = self.birth_price[mint]
            if p0 <= 0 or px <= 0:
                continue
            rise_bps = (px - p0) / p0 * 10_000
            if rise_bps < MIN_RISE_BPS or rise_bps > MAX_RISE_BPS:
                continue
            if px < self.high_price[mint] * (1 - NEAR_HIGH_BPS / 10_000):
                continue
            room = MAX_COST_PER_MINT - held_cost
            size = min(TRANCHE_LAMPORTS, room, state.max_buy_lamports(mint))
            if size < MIN_TRANCHE_LAMPORTS:
                continue
            if free_cash < size + state.tx_fee_lamports():
                continue
            orders.append(
                {
                    "side": "buy",
                    "mint": mint,
                    "quote_lamports": size,
                    "max_slippage_bps": BUY_SLIPPAGE_BPS,
                }
            )
            free_cash -= size + state.tx_fee_lamports()
            if state.committed_position_count() + len(orders) >= MAX_OPEN:
                break
        return orders

    # -- batch callback ------------------------------------------------------
    def on_batch(self, state, batch):
        for e in batch["events"]:
            mint = e["mint"]
            curve = state.curves.get(mint)
            if curve is None:
                continue
            self.note_activity(mint, e["slot"], price_of(curve))
        for m in batch["marks"]:
            mint = m["mint"]
            curve = state.curves.get(mint)
            if curve is None:
                continue
            self.note_activity(mint, m["slot"], price_of(curve))
        if state.seq % 512 == 0:
            self.prune(state.slot)

        orders = self.exit_orders(state)
        orders.extend(self.entry_orders(state, len(orders)))
        return orders[:MAX_ORDERS]


def main():
    bot = SnapbackBot()
    makefun_bot.run(bot.on_batch)


if __name__ == "__main__":
    main()
