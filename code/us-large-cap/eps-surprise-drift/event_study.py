"""Post-announcement drift by consensus EPS surprise (Yahoo eps_est / eps_act), S&P 500 2010-2026.
Surprise measures (all known at the reaction-bar close):
  pct    (act - est)/|est|, clipped +-100 %
  px     (act - est) / raw price on the bar before the reaction (price-scaled SUE)
  dm     px minus the firm's mean px over its previous 8 prints (>= 4), i.e. the beat relative
         to the firm's habitual beat (managed-expectations adjustment)
Decile ranks within calendar quarter of the reaction bar. Sector-residual CAR, entry at the
reaction-bar close."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); U = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(U, "shared")); sys.path.insert(0, os.path.join(U, "..", "shared"))
sys.path.insert(0, os.path.join(U, "quality-value-composite")); sys.path.insert(0, os.path.join(U, "analyst-revision-drift"))
from panel import load_panel
from earnings import load_earnings
from common import sector_map
from ard_common import sector_resid, split_after, div_factor


def surprise_events(close, member):
    sess = close.index; tix = {t: i for i, t in enumerate(close.columns)}
    E = load_earnings()
    E = E.sort_values(["ticker", "date"]); E["gap"] = E.groupby("ticker").date.diff().dt.days
    E = E[(E.gap.isna()) | (E.gap >= 45)]
    E = E[E.ticker.isin(tix) & E.eps_est.notna() & E.eps_act.notna()].copy()
    i_ge = sess.searchsorted(E.date.values, side="left"); i_gt = sess.searchsorted(E.date.values, side="right")
    E["rpos"] = np.where(E.hour.values >= 16, i_gt, i_ge)
    E = E[(E.rpos < len(sess)) & (E.rpos > 0)].copy()
    E["ci"] = E.ticker.map(tix)
    E = E[member.values[E.rpos.values, E.ci.values]].copy()
    raw = close / div_factor(close) * split_after(sess, close.columns)
    E["px_prev"] = raw.values[E.rpos.values - 1, E.ci.values]
    E["pct"] = ((E.eps_act - E.eps_est) / E.eps_est.abs().clip(lower=0.01)).clip(-1, 1)
    E["px"] = ((E.eps_act - E.eps_est) / E.px_prev).clip(-0.05, 0.05)
    g = E.groupby("ticker")["px"]
    E["px_hist"] = g.transform(lambda s: s.shift(1).rolling(8, min_periods=4).mean())
    E["dm"] = E.px - E.px_hist
    E["day"] = sess[E.rpos.values]
    return E.reset_index(drop=True)


if __name__ == "__main__":
    P = load_panel(); close, member = P["close"], P["member"]; sector = sector_map(P)
    ret = close.pct_change(fill_method=None)
    res = sector_resid(ret, member, sector).fillna(0.0).values
    sess = close.index
    E = surprise_events(close, member)
    print("events", len(E))
    cs = np.vstack([np.zeros((1, res.shape[1])), np.cumsum(res, axis=0)])   # cs[k] = sum res[:k]
    def car(a, b):
        b = np.minimum(b, len(sess) - 1)
        return (cs[b + 1, E.ci.values] - cs[a + 1, E.ci.values])            # sum res over (a, b]
    p = E.rpos.values
    E["react"] = (cs[p + 1, E.ci.values] - cs[p - 1, E.ci.values]) * 1e4     # bars p-1..p (2-day)
    for h in [5, 21, 63]:
        E[f"post{h}"] = car(p, p + h) * 1e4
    E["q"] = E.day.dt.to_period("Q")
    rows = []
    for m in ["pct", "px", "dm"]:
        x = E.dropna(subset=[m]).copy()
        x["dec"] = x.groupby("q")[m].transform(lambda s: pd.qcut(s.rank(method="first"), 10, labels=False))
        t = x.groupby("dec")[["react", "post5", "post21", "post63"]].mean().round(1)
        print(f"\n== {m} (N {len(x)}) mean sector-resid bp by decile ==")
        print(t.T.to_string())
        for per, sel in [("IS", x.day.dt.year <= 2017), ("OOS", x.day.dt.year >= 2018)]:
            xx = x[sel]
            for h in [21, 63]:
                hi = xx[xx.dec == 9][f"post{h}"]; lo = xx[xx.dec == 0][f"post{h}"]
                sp = xx[xx.dec >= 7].groupby("q")[f"post{h}"].mean() - xx[xx.dec <= 2].groupby("q")[f"post{h}"].mean()
                rows.append({"measure": m, "period": per, "h": h, "D10-D1": hi.mean() - lo.mean(),
                             "top3-bot3": sp.mean(), "t_q": sp.mean() / sp.std() * np.sqrt(len(sp))})
    out = pd.DataFrame(rows).round(2)
    print(out.to_string())
    out.to_csv(os.path.join(HERE, "event_study_results.csv"), index=False)
    E.to_parquet(os.path.join(HERE, "events.parquet"))
