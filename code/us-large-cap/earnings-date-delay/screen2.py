"""Re-framing: expected date from the firm's own recent spacing,
expected_k = D_{k-1} + median(D_{k-1}-D_{k-2}, D_{k-2}-D_{k-3}, D_{k-3}-D_{k-4}) -- this
captures firms whose reporting cadence drifted -- plus a sparse sector-hedged short book on
late triggers (1 % of capital per event) at grace 2/5 days, exit at reaction bar + 1."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from edd_common import *
from panel import load_panel
sys.path.insert(0, os.path.join(U, "quality-value-composite")); sys.path.insert(0, os.path.join(U, "analyst-revision-drift"))
from common import sector_map, splits_row
from ard_common import sector_resid
from xs_lib import xs_backtest

P = load_panel(); close, member = P["close"], P["member"]; sector = sector_map(P)
ret = close.pct_change(fill_method=None)
res = sector_resid(ret, member, sector).fillna(0.0).values
sess = close.index; tix = {t: i for i, t in enumerate(close.columns)}
E = delay_events(sess)
E = E[E.ticker.isin(tix)].copy(); E["ci"] = E.ticker.map(tix)
# alternative expectation: spacing model (needs d2, d3 too)
Ea = load_earnings().sort_values(["ticker", "date"])
Ea["gap"] = Ea.groupby("ticker")["date"].diff().dt.days
Ea = Ea[(Ea.gap.isna()) | (Ea.gap >= 45)]
g = Ea.groupby("ticker")["date"]
for k in [1, 2, 3, 4]: Ea[f"d{k}"] = g.shift(k)
sp = pd.concat([(Ea.d1 - Ea.d2).dt.days, (Ea.d2 - Ea.d3).dt.days, (Ea.d3 - Ea.d4).dt.days], axis=1).median(axis=1)
Ea["exp2"] = Ea.d1 + pd.to_timedelta(sp, unit="D")
E = E.merge(Ea[["ticker", "date", "exp2"]], on=["ticker", "date"], how="left")
E["delay2"] = (E.date - E.exp2).dt.days
def car(p0, p1, c):
    out = np.zeros(len(c))
    for j, (a, b, ci) in enumerate(zip(p0, p1, c)):
        if b > a: out[j] = res[a + 1:b + 1, ci].sum()
    return out
rows = []
for model, ecol, dcol in [("same-quarter", "expected", "delay"), ("spacing", "exp2", "delay2")]:
    for gr in [2, 5, 10]:
        ev = E.dropna(subset=[ecol]).copy()
        ev["tpos"] = sess.searchsorted((ev[ecol] + pd.Timedelta(days=gr)).values, side="left")
        ev = ev[(ev.tpos < ev.rpos) & (ev.tpos < len(sess))]
        ev = ev[member.values[ev.tpos.values, ev.ci.values]]
        v = car(ev.tpos.values, ev.rpos.values + 1, ev.ci.values) * 1e4
        yrs = sess[ev.tpos.values].year
        mm = pd.Series(v, index=sess[ev.tpos.values]).groupby(pd.Grouper(freq="QE")).mean().dropna()
        # sparse short book: -1 % per active event, sector hedge
        W = pd.DataFrame(0.0, index=sess, columns=close.columns)
        for a, b, t in zip(ev.tpos.values, np.minimum(ev.rpos.values + 1, len(sess) - 1), ev.ticker.values):
            W.iloc[a:b, W.columns.get_loc(t)] -= 0.01      # held from close a to close b
        sec = sector.reindex(close.columns).fillna("UNK")
        H = pd.DataFrame(0.0, index=sess, columns=close.columns)
        for s_, cols in sec.groupby(sec).groups.items():
            cols = list(cols); m = member[cols].astype(float); m = m.div(m.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
            H[cols] = -m.mul(W[cols].sum(axis=1), axis=0)
        net, st = xs_backtest((W + H).loc["2011":], ret.loc["2011":], cost_bps=5.0)
        r = splits_row(net, st)
        rows.append({"model": model, "grace": gr, "N": len(ev), "CAR_bp": v.mean(), "t_q": mm.mean() / mm.std() * np.sqrt(len(mm)),
                     "IS_bp": v[yrs <= 2017].mean(), "OOS_bp": v[yrs >= 2018].mean(), "book_full": r["FULL"], "book_IS": r["IS"], "book_OOS": r["OOS"],
                     "book_gross": r["gross"], "avg_gross": st["AvgGross"]})
out = pd.DataFrame(rows).round(2)
pd.set_option("display.width", 250)
print(out.to_string())
out.to_csv(os.path.join(HERE, "screen2_results.csv"), index=False)
