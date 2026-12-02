"""Screen 3: IS-signed composite (+smo_y6-20 - smo_y1-5) restricted to names whose next month
is an expected earnings month; quintile / linear / beta-hedged. Correlation with the deployed
blend's sleeves."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
exec(open(os.path.join(HERE, "screen2.py")).read().split("# ---------------- (a)")[0])
from earnings import load_earnings
me_sess = month_end_sessions(close.index)
cal2sess = pd.Series(me_sess, index=me_sess + pd.offsets.MonthEnd(0))
mem_me = member.reindex(me_sess).fillna(False)
def to_sess(s):
    s = s.reindex(cal2sess.index); s.index = cal2sess.values; return s.reindex(me_sess)
S = {k: to_sess(seasonal_signal(mret, years=range(a, b + 1), min_years=5, kind="smo")) for k, (a, b) in {"y1-5": (1, 5), "y6-20": (6, 20)}.items()}
E = load_earnings(); E["m"] = E.date + pd.offsets.MonthEnd(0)
ann = pd.crosstab(E.m, E.ticker).gt(0).reindex(columns=close.columns, fill_value=False)
ann = ann.reindex(pd.date_range("2008-01-31", "2027-12-31", freq="ME"), fill_value=False)
exp_next = to_sess(ann.shift(11).astype(float)).fillna(0).astype(bool)
M = ret.where(member).mean(axis=1).fillna(0.0)
beta = ret.rolling(252, min_periods=200).cov(M).div(M.rolling(252, min_periods=200).var(), axis=0)
mw = member.astype(float); mw = mw.div(mw.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
def hedge(w):
    b = (w * beta.reindex(w.index).fillna(1.0)).sum(axis=1)
    return w - mw.reindex(w.index).mul(b, axis=0)
m = mem_me & exp_next & (S["y1-5"].notna() | S["y6-20"].notna())
z1 = sector_z(S["y1-5"], sector, m); z6 = sector_z(S["y6-20"], sector, m)
comp = (z6.fillna(0) - z1.fillna(0)).where(m)
rows, nets = [], {}
for name, kind, bh in [("comp_earn_q", "quintile", False), ("comp_earn_lin", "linear", False), ("comp_earn_q_bh", "quintile", True)]:
    w = book_weights(comp, m & comp.notna(), kind=kind)
    if bh: w = hedge(w)
    wd = w.reindex(close.index).ffill().fillna(0.0).loc["2011-01-01":]
    net, st = xs_backtest(wd, ret.loc["2011-01-01":], cost_bps=5.0, name=name)
    r = splits_row(net, st); r["sig"] = name; r["avg_names"] = st["AvgNames"]; rows.append(r); nets[name] = net
    net.to_frame().to_parquet(os.path.join(HERE, f"nets_s3_{name}.parquet"))
out = pd.DataFrame(rows).set_index("sig").round(3)
print(out.to_string())
yr = nets["comp_earn_q"].groupby(nets["comp_earn_q"].index.year).apply(lambda x: x.mean() / x.std() * np.sqrt(252)).round(2)
print("yearly Sharpe comp_earn_q:", yr.to_dict())
sl = pd.read_parquet(os.path.join(U, "large-cap-sleeve-blend", "nets_0_sleeves.parquet"))
bl = pd.read_parquet(os.path.join(U, "large-cap-sleeve-blend", "nets_0_blend_weightlevel.parquet"))
J = pd.concat([nets["comp_earn_q"].rename("SEAS"), sl, bl], axis=1).dropna()
print("corr with blend sleeves:", J.corr()["SEAS"].round(3).to_dict())
out.to_csv(os.path.join(HERE, "screen3_results.csv"))
