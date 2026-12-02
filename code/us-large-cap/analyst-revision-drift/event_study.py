"""Event-time sector-residual returns around analyst actions; timezone check."""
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
R = res.values; tix = {t: i for i, t in enumerate(close.columns)}

d = pd.read_parquet(ACTIONS)
d = d[d.ticker.isin(tix)]
# timezone check: raw UTC date as anchor, by UTC hour bucket, signed reaction for up/down
d["ts"] = pd.to_datetime(d.ts)
d["sign"] = np.where(d.action == "up", 1, np.where(d.action == "down", -1, 0))
ud = d[d.sign != 0].copy()
ud["anchor"] = ud.ts.dt.normalize()
pos = sess.searchsorted(ud["anchor"].values)
ud["pos"] = pos
def prof(sub, offs=range(-2, 3)):
    out = {}
    for o in offs:
        p = sub.pos.values + o
        ok = (p >= 0) & (p < len(sess))
        v = R[p[ok], [tix[t] for t in sub.ticker.values[ok]]] * sub.sign.values[ok]
        out[o] = np.nanmean(v) * 1e4
    return out
ud["hb"] = pd.cut(ud.ts.dt.hour, [-1, 5, 9, 13, 16, 20, 23], labels=["00-05", "06-09", "10-13", "14-16", "17-20", "21-23"])
print("signed sector-resid ret (bp) by offset from UTC-date session, by UTC hour:")
for hb, sub in ud.groupby("hb", observed=True):
    print(hb, len(sub), {k: round(v, 1) for k, v in prof(sub).items()})
