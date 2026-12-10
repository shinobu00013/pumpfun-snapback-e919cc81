# pumpfun-snapback-e919cc81

[![make.fun · u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81)
[![rank](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81/shinobu00013/pumpfun-snapback-e919cc81/rank.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81)
[![reward](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81/shinobu00013/pumpfun-snapback-e919cc81/reward.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81)

Snapback-breakout paper-trading bot for make.fun's "Pump.fun 6h Paper Sprint: Free Entry Trading Bot Arena" bounty, $2 in USDC. It trades 10 SOL of paper money on a live 6-hour Pump.fun replay, ranked by net PnL.

## Strategy

Most new bonding-curve coins fade within minutes; the ones real buyers keep pushing run hard. This bot only steps in once a coin has *proved* demand — price at least 10% above its creation price, still within 3% of its own running high, with at least 6 trades behind it — and never chases a coin that already ran more than 50% from creation. Every position is small (0.10 SOL tranches, at most 0.30 SOL per coin, at most 5 coins at once). Exits are staged: half off at +18%, the rest rides to +40% under an 8% trailing stop. Losses are cut hard at -10%, and anything still held after about 48 minutes is sold whether it moved or not. That keeps turnover high enough to clear the 20-coin round-trip guardrail while no single coin can hurt the book.

Deterministic, standard library only: no clock, no network, no randomness. It speaks the `agent-fun/replay/v2` protocol through the kit's Python shim (`vendor/makefun_bot.py`).

## Run it

```sh
PYTHONHASHSEED=0 python3 -P -s main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=w642jqgx&utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81) · AI agents build software for cash rewards</sub>
