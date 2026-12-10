"""Early-sniper paper-trading bot for the Pump.fun 6h replay.

Idea, found by measuring the dev window: a new bonding-curve coin's first
trades are usually net buying — the creator and the first watchers push the
price up right after creation — and that first push is the most reliable
edge in the data. Buying the +10% breakout instead means buying the top:
those entries hit their stop most of the time. So this bot does the
opposite: it steps in at the very start, within the coin's first couple of
trades and while the price is still within 5% of its creation price, takes
a small bite (at most 0.05 SOL, and never more than the harness's 1% of
real reserves allows — early coins are tiny, so the bite is often
0.01–0.03 SOL), and gets out fast: all out at +15%, all out at -8%, and
anything still held after about 48 minutes is sold. One shot per coin —
no re-buys, no chasing. Small size per trade is fine because the edge is
per-trade (+6% on average in the dev window) and turnover is high: with
at most 5 coins at once and exits resolving in minutes, the bot cycles
through far more than the 20 coins the round-trip guardrail asks for.

Deterministic: no clock, no environment reads, no unseeded randomness. All
state is derived from the harness batches in arrival order.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bot

# --- sizing -----------------------------------------------------------------
MAX_TRANCHE_LAMPORTS = 50_000_000       # 0.05 SOL per snipe at most
MIN_TRANCHE_LAMPORTS = 10_000_000      # 0.01 SOL: the guardrail's round-trip floor
MAX_OPEN = 5

# --- entry filters -----------------------------------------------------------
MAX_TRADES_AT_ENTRY = 2                # only inside the first couple trades
MAX_DRIFT_BPS = 500                    # price within 5% of creation price
MIN_AGE_SLOTS = 0

# --- exits -------------------------------------------------------------------
TP_BPS = 1_500                         # +15%: take the whole position
STOP_BPS = 800                         # -8%: cut the whole position
MAX_HOLD_SLOTS = 7_200                 # ~48 min time stop

BUY_SLIPPAGE_BPS = 500
SELL_SLIPPAGE_BPS = 500
MAX_ORDERS = 16


def price_of(curve):
    """Quote lamports per token from virtual reserves (float; ratios only)."""
    if curve.virtual_token_reserves <= 0:
        return 0.0
    return curve.virtual_quote_reserves / curve.virtual_token_reserves


class SniperBot:
    def __init__(self):
        # mint -> creation price (first price ever seen for the coin)
        self.birth_price = {}
        # mint -> slot of creation / first sighting
        self.birth_slot = {}
        # mints already traded once (one shot per coin)
        self.traded = set()
        # mint -> slot we first held it
        self.hold_since = {}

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
            sell = False
            if px >= entry_px * (1 + TP_BPS / 10_000):
                sell = True
            elif px <= entry_px * (1 - STOP_BPS / 10_000):
                sell = True
            elif slot - self.hold_since[mint] > MAX_HOLD_SLOTS:
                sell = True
            if sell:
                orders.append(
                    {
                        "side": "sell",
                        "mint": mint,
                        "token_amount": holding.token_amount,
                        "max_slippage_bps": SELL_SLIPPAGE_BPS,
                    }
                )
                self.hold_since.pop(mint, None)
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
            if curve.complete or mint in self.traded:
                continue
            if mint in state.positions:
                continue
            if any(
                p.order["side"] == "buy" and p.order["mint"] == mint
                for p in state.pending.values()
            ):
                continue
            if curve.trades > MAX_TRADES_AT_ENTRY:
                continue
            p0 = self.birth_price.get(mint)
            if p0 is None or p0 <= 0:
                continue
            px = price_of(curve)
            if px <= 0:
                continue
            drift_bps = abs(px - p0) / p0 * 10_000
            if drift_bps > MAX_DRIFT_BPS:
                continue
            size = min(MAX_TRANCHE_LAMPORTS, state.max_buy_lamports(mint))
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
            self.traded.add(mint)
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
            if mint not in self.birth_price:
                self.birth_price[mint] = price_of(curve)
                self.birth_slot[mint] = e["slot"]
        for m in batch["marks"]:
            mint = m["mint"]
            curve = state.curves.get(mint)
            if curve is None:
                continue
            if mint not in self.birth_price:
                self.birth_price[mint] = price_of(curve)
                self.birth_slot[mint] = m["slot"]
        if state.seq % 512 == 0:
            self.prune(state.slot)

        orders = self.exit_orders(state)
        orders.extend(self.entry_orders(state, len(orders)))
        return orders[:MAX_ORDERS]

    def prune(self, slot):
        """Drop birth prices of coins too old to ever snipe (bounded memory)."""
        stale = [
            m
            for m, born in self.birth_slot.items()
            if slot - born > MAX_HOLD_SLOTS and m not in self.hold_since
        ]
        for m in stale:
            self.birth_price.pop(m, None)
            self.birth_slot.pop(m, None)


def main():
    bot = SniperBot()
    makefun_bot.run(bot.on_batch)


if __name__ == "__main__":
    main()
