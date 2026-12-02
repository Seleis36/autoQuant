"""Screen 4: neighbourhood of the earnings-month seasonal composite (linear, sector-neutral):
short-lag window, long-lag window, costs."""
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
E = load_earnings(); E["m"] = E.date + pd.offsets.MonthEnd(0)
ann = pd.crosstab(E.m, E.ticker).gt(0).reindex(columns=close.columns, fill_value=False)
ann = ann.reindex(pd.date_range("2008-01-31", "2027-12-31", freq="ME"), fill_value=False)
exp_next = to_sess(ann.shift(11).astype(float)).fillna(0).astype(bool)
cache = {}
def sig(a, b):
    if (a, b) not in cache:
        cache[(a, b)] = to_sess(seasonal_signal(mret, years=range(a, b + 1), min_years=min(5, b - a + 1), kind="smo"))
    return cache[(a, b)]
rows = []
def run(short, long, cost=5.0, wshort=1.0, name=None):
    s1, s6 = sig(*short), sig(*long)
    m = mem_me & exp_next & (s1.notna() | s6.notna())
    z1 = sector_z(s1, sector, m); z6 = sector_z(s6, sector, m)
    comp = (z6.fillna(0) - wshort * z1.fillna(0)).where(m)
    w = book_weights(comp, m & comp.notna(), kind="linear")
    wd = w.reindex(close.index).ffill().fillna(0.0).loc["2011-01-01":]
    net, st = xs_backtest(wd, ret.loc["2011-01-01":], cost_bps=cost)
    r = splits_row(net, st); r["sig"] = name or f"s{short}_l{long}_c{cost}_w{wshort}"; rows.append(r)
for short in [(1, 3), (1, 5), (1, 7), (2, 5)]:
    run(short, (6, 20))
for long in [(4, 20), (8, 20), (6, 15), (6, 25)]:
    run((1, 5), long)
run((1, 5), (6, 20), wshort=0.5); run((1, 5), (6, 20), wshort=2.0)
run((1, 5), (6, 20), cost=10.0); run((1, 5), (6, 20), cost=2.0)
out = pd.DataFrame(rows).set_index("sig").round(3)
pd.set_option("display.width", 250)
print(out.to_string())
out.to_csv(os.path.join(HERE, "screen4_robust_results.csv"))
