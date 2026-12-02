"""Screen 2 (re-framings):
(a) pre-sample 2000-2010 at monthly frequency (PIT membership, survivorship-biased prices);
(b) IS-chosen direction per lag window and the IS-signed composite (+smo_y6-20, -smo_y1-5);
(c) earnings-month split: is next month an expected earnings month (same month as an
    announcement 12 months earlier, known in advance)?
(d) beta-hedged versions."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from rs_common import *
from panel import load_panel
from universe import membership_matrix
from earnings import load_earnings
from trading_calendar import month_end_sessions
sys.path.insert(0, os.path.join(U, "quality-value-composite"))
from common import sector_map, sector_z, book_weights, splits_row
from xs_lib import xs_backtest, ic_series, zscore_xs

P = load_panel()
close, member = P["close"], P["member"]
sector = sector_map(P)
sec = sector.reindex(close.columns).fillna("UNK")
ret = close.pct_change(fill_method=None)
rd = daily_returns_long(close)
mret = monthly_returns(rd, None)
pd.set_option("display.width", 250)

# ---------------- (a) monthly pre-sample 2000-2010 -----------------
cal = mret.index
Mm = membership_matrix(cal, min_date="1996-01-01").reindex(columns=mret.columns, fill_value=False)
fwdm = mret.shift(-1)
rows = []
for kind in ["same", "smo"]:
    for Y in [(1, 5), (6, 20), (2, 20)]:
        s = seasonal_signal(mret, years=range(Y[0], Y[1] + 1), min_years=5, kind=kind)
        mask = Mm & s.notna() & fwdm.notna()
        z = sector_z(s, sector, mask)
        fr = fwdm.where(mask)
        for _, cols in sec.groupby(sec).groups.items():
            cols = list(cols); fr[cols] = fr[cols].sub(fr[cols].mean(axis=1), axis=0)
        ic = ic_series(z, fr, mask)
        w = book_weights(z, mask & z.notna(), kind="quintile")
        pr = (w * fwdm.fillna(0)).sum(axis=1)
        for lab, (a, b) in {"2000-10": ("2000-01", "2010-12"), "2011-17": ("2011-01", "2017-12"), "2018-26": ("2018-01", "2026-12")}.items():
            icp = ic.loc[a:b].dropna(); prp = pr.loc[a:b]
            rows.append({"sig": f"{kind}_y{Y[0]}-{Y[1]}", "period": lab, "N": int(mask.sum(axis=1).loc[a:b].median()),
                         "IC": icp.mean(), "IC_t": icp.mean() / icp.std() * np.sqrt(len(icp)),
                         "grossSh_m": prp.mean() / prp.std() * np.sqrt(12)})
A = pd.DataFrame(rows).round(3)
print("(a) monthly pre-sample (gross, quintile sector-neutral, monthly returns)")
print(A.pivot(index="sig", columns="period", values=["IC", "IC_t", "grossSh_m"]).to_string())

# --------------- daily books for (b) (c) (d) -------------------------
me_sess = month_end_sessions(close.index)
cal2sess = pd.Series(me_sess, index=me_sess + pd.offsets.MonthEnd(0))
mem_me = member.reindex(me_sess).fillna(False)
def to_sess(s):
    s = s.reindex(cal2sess.index); s.index = cal2sess.values; return s.reindex(me_sess)
S = {k: to_sess(seasonal_signal(mret, years=range(a, b + 1), min_years=5, kind="smo")) for k, (a, b) in {"y1-5": (1, 5), "y6-20": (6, 20)}.items()}
M = ret.where(member).mean(axis=1).fillna(0.0)
beta = ret.rolling(252, min_periods=200).cov(M).div(M.rolling(252, min_periods=200).var(), axis=0)
mw = member.astype(float); mw = mw.div(mw.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
def hedge(w):
    b = (w * beta.reindex(w.index).fillna(1.0)).sum(axis=1)
    return w - mw.reindex(w.index).mul(b, axis=0)
rows = []
def run(z, mask, name, bh=False, kind="quintile"):
    w = book_weights(z, mask & z.notna(), kind=kind)
    if bh: w = hedge(w)
    wd = w.reindex(close.index).ffill().fillna(0.0).loc["2011-01-01":]
    net, st = xs_backtest(wd, ret.loc["2011-01-01":], cost_bps=5.0, name=name)
    r = splits_row(net, st); r["sig"] = name; rows.append(r)
    net.to_frame().to_parquet(os.path.join(HERE, f"nets_s2_{name}.parquet"))
    return net
zs = {}
for k, s in S.items():
    mask = mem_me & s.notna()
    zs[k] = sector_z(s, sector, mask)
run(-zs["y1-5"], mem_me & zs["y1-5"].notna(), "neg_smo_y1-5")
run(-zs["y1-5"], mem_me & zs["y1-5"].notna(), "neg_smo_y1-5_bh", bh=True)
run(zs["y6-20"], mem_me & zs["y6-20"].notna(), "smo_y6-20_bh", bh=True)
comp = zs["y6-20"].fillna(0) - zs["y1-5"].fillna(0)
cm = mem_me & (zs["y6-20"].notna() | zs["y1-5"].notna())
run(comp.where(cm), cm, "composite")
run(comp.where(cm), cm, "composite_bh", bh=True)
# (c) expected earnings month: an announcement fell in the same calendar month 12 months earlier
E = load_earnings()
E["m"] = E.date + pd.offsets.MonthEnd(0)
ann = pd.crosstab(E.m, E.ticker).gt(0).reindex(columns=close.columns, fill_value=False)
ann = ann.reindex(pd.date_range("2008-01-31", "2027-12-31", freq="ME"), fill_value=False)
exp_next = ann.shift(11)          # row t (cal month-end): month t+1 had an announcement a year before
exp_next = to_sess(exp_next.astype(float)).fillna(0).astype(bool)
for k in ["y1-5", "y6-20"]:
    sgn = -1 if k == "y1-5" else 1
    for lab, sel in [("earnmonth", exp_next), ("nonearn", ~exp_next)]:
        m = mem_me & zs[k].notna() & sel
        run(sgn * zs[k].where(m), m, f"{'neg_' if sgn < 0 else ''}smo_{k}_{lab}")
out = pd.DataFrame(rows).set_index("sig").round(3)
print(out.to_string())
out.to_csv(os.path.join(HERE, "screen2_results.csv"))
A.to_csv(os.path.join(HERE, "screen2_presample.csv"), index=False)
