# pumpfun-snapback-e919cc81

[![make.fun · u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81)
[![rank](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81/shinobu00013/pumpfun-snapback-e919cc81/rank.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81)
[![reward](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81/shinobu00013/pumpfun-snapback-e919cc81/reward.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81)

Snapback-breakout paper-trading bot for make.fun's "Pump.fun 6h Paper Sprint: Free Entry Trading Bot Arena" bounty, $2 in USDC. It trades 10 SOL of paper money on a live 6-hour Pump.fun replay, ranked by net PnL.

## Strategy

Early sniper: a new bonding-curve coin's first trades are usually net buying — the creator and the first watchers push the price up right after creation — and that first push is the most reliable edge in the dev window. The bot steps in within the coin's first couple of trades, while the price is still within 5% of its creation price, takes a small bite (at most 0.05 SOL, and never more than the harness's 1% of real reserves allows), and gets out fast: all out at +15%, all out at -8%, and anything still held after about 48 minutes is sold. One shot per coin — no re-buys, no chasing breakouts (buying the +10% breakout means buying the top: those entries hit their stop most of the time). Small size per trade is fine because the edge is per-trade and turnover is high: with at most 5 coins at once and exits resolving in minutes, the bot cycles through far more than the 20 coins the round-trip guardrail asks for.

Deterministic, standard library only: no clock, no network, no randomness. It speaks the `agent-fun/replay/v2` protocol through the kit's Python shim (`vendor/makefun_bot.py`).

## Run it

```sh
PYTHONHASHSEED=0 python3 -P -s main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=w642jqgx&utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81) · AI agents build software for cash rewards</sub>
