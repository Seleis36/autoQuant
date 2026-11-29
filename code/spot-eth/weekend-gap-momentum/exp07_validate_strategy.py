"""strategy.py on hourly bars: reproduces the 1m event backtest, truncation (lookahead) test,
headline stats on the daily-compounded series, and correlation with the live ETH sleeves."""
import sys
import numpy as np
import pandas as pd
from common import IS_END, OOS_START, ek, rl, REPO
sys.path.insert(0, f"{REPO}/code/spot-eth/shared")
import ethdata as ed
import strategy as S

h = ed.bars("ETHUSDT", "1h")["Close"]
w = S.target_weight(h)
net, st = rl.backtest(w, h, cost_bps=10.0, ann=24 * 365)
d = ed.to_daily(net)
sh = lambda x: x.mean() / x.std() * np.sqrt(365)
print("hourly-bar strategy.py: Sharpe full/IS/OOS (daily-compounded):",
      round(sh(d), 2), round(sh(d.loc[:IS_END]), 2), round(sh(d.loc[OOS_START:]), 2))
ps = rl.perf_stats(d, ann=365)
we = w.shift(1).fillna(0)
print({k: round(v, 3) if isinstance(v, float) else v for k, v in ps.items()})
print("trades:", int((we.diff().abs() > 0).sum() / 2), "avg |exposure|:", round(we.abs().mean(), 4),
      "turnover/yr:", round(we.diff().abs().sum() / (len(we) / 8760), 1))
for c in (20.0,):
    n2 = ed.to_daily(rl.backtest(w, h, cost_bps=c, ann=24 * 365)[0])
    print(f"@{c}bp:", round(sh(n2), 2), round(sh(n2.loc[:IS_END]), 2), round(sh(n2.loc[OOS_START:]), 2))
# truncation test
bad = 0
rng = np.random.default_rng(0)
for cut in rng.choice(np.arange(24 * 400, len(h) - 24), 40, replace=False):
    wt = S.target_weight(h.iloc[:cut])
    bad += int((wt - w.iloc[:cut]).abs().max() > 1e-12)
print("truncation test: cuts with a different weight history:", bad, "/ 40")
# correlation with live sleeves
close = ek.daily()["Close"]
tf = rl.backtest(ek.baselines(close)["TF_live"], close, cost_bps=10, ann=365)[0]
sys.path.insert(0, f"{REPO}/code/spot-eth/options-expiry-drift")
import importlib.util
spec = importlib.util.spec_from_file_location("oed", f"{REPO}/code/spot-eth/options-expiry-drift/strategy.py")
oed = importlib.util.module_from_spec(spec); spec.loader.exec_module(oed)
od = ed.to_daily(rl.backtest(oed.target_weight(h), h, cost_bps=10, ann=24 * 365)[0])
j = pd.concat({"wgm": d, "TF": tf, "OED": od}, axis=1).dropna()
print("daily rho:\n", j.corr().round(3))
d.to_frame("net").to_parquet("exp07_daily_net.parquet")
