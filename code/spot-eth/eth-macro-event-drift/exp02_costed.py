"""Costed long [T-k, T) on ETH at 10 bp/side (exit before the print), daily P&L stream with flat
days, Sharpe ANN 365. Gates: none / ETH above SMA40 (known at the prior daily close) / below.
Also the 'free-ride' view: average weight of the live TF on event days (a sleeve already long
earns the drift without paying the round trip)."""
import os
import sys

import numpy as np
import pandas as pd

from exp01_event_drift import REPO, SPLITS, events, price_grid, win_ret

sys.path.insert(0, os.path.join(REPO, "code", "spot-eth", "shared"))
import evalkit as ek  # noqa: E402

logp = price_grid("ETHUSDT")
ev = events.event_times("2017-09-01")
ev = ev[(ev.t > logp.index[0] + pd.Timedelta(days=20)) & (ev.t < logp.index[-1] - pd.Timedelta(hours=1))]
close = ek.daily()["Close"]
gate = (close > close.rolling(40).mean()).shift(1)      # state at the previous daily close
tfw = ek.baselines(close)["TF_live"].shift(1)
days = pd.date_range("2017-09-01", close.index.max(), freq="D")
sh = lambda x: x.mean() / x.std() * np.sqrt(365) if x.std() > 0 else np.nan
rows = []
for k in (1, 2, 3, 6, 12):
    for cost in (0.0, 10.0):
        r = np.expm1(win_ret(logp, ev.t, -k, 0)) - 2 * cost / 1e4
        e = ev.assign(r=r, day=(ev.t - pd.Timedelta(hours=k)).dt.normalize())
        e["g"] = gate.reindex(e.day).values
        for gname, sel in (("none", e), ("uptrend", e[e.g == True]), ("downtrend", e[e.g == False])):  # noqa: E712
            pnl = sel.groupby("day")["r"].sum().reindex(days).fillna(0.0)
            row = {"k": k, "cost": cost, "gate": gname, "n/yr": len(sel) / (len(days) / 365),
                   "bp/ev": sel.r.mean() * 1e4, "Full": sh(pnl)}
            for h, (a, b) in SPLITS.items():
                row[h] = sh(pnl.loc[a:b])
                row[f"bp_{h}"] = sel[(sel.t >= a) & (sel.t <= b)].r.mean() * 1e4
            rows.append(row)
out = pd.DataFrame(rows)
pd.set_option("display.width", 200)
print(out.round(2).to_string(index=False))
out.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "exp02_costed.csv"), index=False)
d = ev.t.dt.normalize()
print("\nlive TF average weight on event days:", round(tfw.reindex(d).mean(), 3),
      "| share of events with TF > 0:", round((tfw.reindex(d) > 0).mean(), 3))
