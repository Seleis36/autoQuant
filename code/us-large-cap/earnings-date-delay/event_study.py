"""Event study: sector-residual returns around late (and early) earnings announcements."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from edd_common import *
from panel import load_panel
sys.path.insert(0, os.path.join(U, "quality-value-composite")); sys.path.insert(0, os.path.join(U, "analyst-revision-drift"))
from common import sector_map
from ard_common import sector_resid

P = load_panel(); close, member = P["close"], P["member"]; sector = sector_map(P)
ret = close.pct_change(fill_method=None)
res = sector_resid(ret, member, sector).fillna(0.0).values
sess = close.index; tix = {t: i for i, t in enumerate(close.columns)}
E = delay_events(sess)
E = E[E.ticker.isin(tix)].copy(); E["ci"] = E.ticker.map(tix)
E = E[member.values[np.clip(E.rpos.values, 0, len(sess) - 1), E.ci.values]]
print("events", len(E), "delay quantiles", E.delay.quantile([.01, .05, .1, .25, .5, .75, .9, .95, .99]).to_dict())
def car(p0, p1, c):
    """sum of resid returns over bars (p0, p1] per event."""
    out = np.zeros(len(c))
    for j, (a, b, ci) in enumerate(zip(p0, p1, c)):
        if b > a: out[j] = res[a + 1:b + 1, ci].sum()
    return out
rows = []
for g in [0, 3, 7, 14]:
    for lab, sel in [("late", E.delay >= g + 1)]:
        ev = E[sel].copy()
        # trigger = first session >= expected + g days (+1 so that 'not yet by expected+g' is observable at that close)
        tpos = sess.searchsorted((ev.expected + pd.Timedelta(days=g)).values, side="left")
        ev["tpos"] = tpos
        ev = ev[ev.tpos < ev.rpos]                      # still unannounced at the trigger close
        for h in [0, 1, 5]:
            v = car(ev.tpos.values, ev.rpos.values + h, ev.ci.values) * 1e4
            pre = car(ev.tpos.values, ev.rpos.values - 1, ev.ci.values) * 1e4
            rx = car(ev.rpos.values - 1, ev.rpos.values, ev.ci.values) * 1e4
            yrs = sess[ev.tpos.values].year
            mm = pd.Series(v, index=sess[ev.tpos.values]).groupby(pd.Grouper(freq="QE")).mean().dropna()
            rows.append({"grace": g, "exit_h": h, "N": len(ev), "N_per_yr": len(ev) / 16.8, "hold_bars": (ev.rpos + h - ev.tpos).mean(),
                         "CAR_bp": v.mean(), "t_q": mm.mean() / mm.std() * np.sqrt(len(mm)), "pre_bp": pre.mean(), "react_bp": rx.mean(),
                         "IS": v[yrs <= 2017].mean(), "OOS": v[yrs >= 2018].mean(), "hit<0": (v < 0).mean()})
# baseline: all announcements, reaction-day return by delay bucket
E["rx"] = car(E.rpos.values - 1, E.rpos.values, E.ci.values) * 1e4
E["post5"] = car(E.rpos.values, E.rpos.values + 5, E.ci.values) * 1e4
E["post21"] = car(E.rpos.values, np.minimum(E.rpos.values + 21, len(sess) - 1), E.ci.values) * 1e4
E["bucket"] = pd.cut(E.delay, [-400, -15, -8, -3, 2, 7, 14, 400])
print(E.groupby("bucket", observed=True)[["rx", "post5", "post21"]].agg(["mean", "count"]).round(1).to_string())
out = pd.DataFrame(rows).round(2)
pd.set_option("display.width", 250)
print(out.to_string())
out.to_csv(os.path.join(HERE, "event_study_results.csv"), index=False)
