"""Cumulative sector-residual returns after analyst actions (entry at the close of the
reaction session, day 0). Categories: up/down, init by grade, PT raise/lower on maintains."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ard_common import *
from panel import load_panel
sys.path.insert(0, os.path.join(U, "quality-value-composite"))
from common import sector_map

P = load_panel()
close, member = P["close"], P["member"]
sector = sector_map(P)
ret = close.pct_change(fill_method=None)
res = sector_resid(ret, member, sector)
sess = close.index
R = res.fillna(0.0).values; Mm = member.values
tix = {t: i for i, t in enumerate(close.columns)}

d = load_actions()
d = d[d.ticker.isin(tix)].copy()
d["day"] = to_session(d["cal_day"], sess).values
d = d.dropna(subset=["day"])
d["pos"] = sess.searchsorted(pd.DatetimeIndex(d["day"]))
d["ci"] = d.ticker.map(tix)
d = d[Mm[d.pos.values, d.ci.values]]          # member on reaction day
BUY = {"buy", "outperform", "overweight", "strong buy", "positive", "accumulate", "add", "sector outperform", "market outperform", "top pick", "conviction buy", "long-term buy", "sector overweight", "speculative buy"}
SELL = {"sell", "underperform", "underweight", "strong sell", "reduce", "negative", "sector underperform", "market underperform", "sector underweight"}
g = d.to_grade.str.lower().str.strip()
lr = np.log(d.pt / d.pt_prior).where((d.pt > 0) & (d.pt_prior > 0))
cats = {
    "up": d.action == "up", "down": d.action == "down",
    "init_buy": (d.action == "init") & g.isin(BUY), "init_sell": (d.action == "init") & g.isin(SELL),
    "init_hold": (d.action == "init") & ~g.isin(BUY | SELL),
    "pt_raise": (d.action.isin(["main", "reit"])) & (lr > 0), "pt_lower": (d.action.isin(["main", "reit"])) & (lr < 0),
    "pt_raise_big": (d.action.isin(["main", "reit"])) & (lr > 0.10), "pt_lower_big": (d.action.isin(["main", "reit"])) & (lr < -0.10),
}
OFFS = [-21, -5, -1, 0, 1, 5, 10, 21, 42, 63]
def car(sub, a, b):
    """mean cumulative resid return over (a, b] offsets relative to pos (b>=a)."""
    p = sub.pos.values; c = sub.ci.values
    tot = np.zeros(len(sub))
    for o in range(a + 1, b + 1):
        q = p + o; ok = (q >= 0) & (q < len(sess))
        tot[ok] += R[q[ok], c[ok]]
    return tot
rows = []
for k, m in cats.items():
    sub = d[m.values]
    # dedupe: one event per ticker-day per category
    sub = sub.drop_duplicates(["ticker", "pos"])
    sub = sub[sub.pos + 63 < len(sess)]
    row = {"cat": k, "N": len(sub)}
    for a, b in [(-21, -1), (-1, 0), (0, 1), (0, 5), (0, 21), (0, 63)]:
        v = car(sub, a, b) * 1e4
        row[f"({a},{b}]"] = round(v.mean(), 1)
        if (a, b) in [(0, 21), (0, 63)]:
            yrs = sub.day.dt.year.values
            # t-stat clustered by month (rough): monthly means
            mm = pd.Series(v, index=sub.day.values).groupby(pd.Grouper(freq="ME")).mean().dropna()
            row[f"t{b}"] = round(mm.mean() / mm.std() * np.sqrt(len(mm)), 1)
            row[f"IS{b}"] = round(v[yrs <= 2017].mean(), 1); row[f"OOS{b}"] = round(v[yrs >= 2018].mean(), 1)
    rows.append(row)
out = pd.DataFrame(rows).set_index("cat")
pd.set_option("display.width", 250)
print(out.to_string())
out.to_csv(os.path.join(HERE, "event_profile_results.csv"))
