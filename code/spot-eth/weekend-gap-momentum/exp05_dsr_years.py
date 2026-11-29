"""Deflated Sharpe (trial count = every costed cell evaluated so far) and year-by-year P&L of the
two candidate forms; correlation with the live ETH sleeves."""
import numpy as np
import pandas as pd
from scipy.stats import skew, kurtosis
from common import IS_END, OOS_START, ek, rl
from exp04_legs_and_robustness import run

days = pd.date_range("2017-09-01", "2026-11-27", freq="D")
N_TRIALS = 30 + 10  # exp03 grid + exp04 legs/variants
for name, kw in {"ls_thr1_6h": {}, "ls_cont_6h": {"cont": True}}.items():
    net, side = run("ETHUSDT", **kw)
    d = net.reindex(days).fillna(0.0)
    sr = d.mean() / d.std() * np.sqrt(365)
    dsr = rl.deflated_sharpe(sr, len(d), N_TRIALS, skew=skew(d), kurt=kurtosis(d, fisher=False))
    yr = d.groupby(d.index.year).agg(["sum", lambda x: (x != 0).sum()])
    yr.columns = ["sum_logret", "n"]
    print(f"\n{name}: Sharpe {sr:.2f}, skew {skew(d):.1f}, DSR({N_TRIALS} trials) {dsr}")
    print(yr.T.round(3).to_string())
    close = ek.daily()["Close"]
    tf = ek.baselines(close)["TF_live"]
    tfnet = rl.backtest(tf, close, cost_bps=10, ann=365)[0]
    j = pd.concat([d, tfnet], axis=1).dropna()
    print("rho vs live TF (daily):", round(j.corr().iloc[0, 1], 3))
