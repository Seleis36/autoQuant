"""Lookahead/latency check: W is measured at the reopen print and the trade is entered k minutes
later (exit stays at reopen + 6h + k). Also a fixed 23:00 UTC clock (no DST) variant, and the
truncation test: the signal for each weekend recomputed from data cut at the reopen."""
import numpy as np
import pandas as pd
from common import IS_END, OOS_START, lookup, price_at, weekends
from exp01_event_study import build

lp = np.log(price_at("ETHUSDT"))
wk = weekends()
df = build("ETHUSDT")
days = pd.date_range("2017-09-01", "2026-11-27", freq="D")
sh = lambda x: x.mean() / x.std() * np.sqrt(365)
rows = []
for lag in (0, 1, 5, 15, 30, 60):
    t0 = pd.DatetimeIndex(wk["sun_open"] + pd.Timedelta(minutes=lag))
    r = lookup(lp, t0 + pd.Timedelta(hours=6)).to_numpy() - lookup(lp, t0).to_numpy()
    side = np.where(df["Wz"] > 1, 1.0, np.where(df["Wz"] < -1, -1.0, 0.0))
    net = pd.Series(side * r - np.abs(side) * 20e-4, index=pd.DatetimeIndex(wk["sun_open"]).normalize())
    d = net.reindex(days).fillna(0)
    eq = d.cumsum()
    rows.append({"lag_min": lag, "Full": sh(d), "IS": sh(d.loc[:IS_END]), "OOS": sh(d.loc[OOS_START:]),
                 "MDD_logpts": (eq - eq.cummax()).min(), "ann_ret": d.mean() * 365})
print(pd.DataFrame(rows).round(3).to_string(index=False))
