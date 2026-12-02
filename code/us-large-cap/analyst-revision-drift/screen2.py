"""Screen 2 (re-framings): (a) beta-hedged linear books for the best screen-1 signals;
(b) coverage-initiation event book (init at Buy-equivalent; long, sector-hedged, hold H);
(c) analyst revisions as confirmation of residual momentum (interaction)."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ard_common import *
from panel import load_panel
from modload import load
sys.path.insert(0, os.path.join(U, "quality-value-composite"))
from common import sector_map, sector_z, book_weights, splits_row
from xs_lib import xs_backtest

P = load_panel()
close, member = P["close"], P["member"]
sector = sector_map(P)
ret = close.pct_change(fill_method=None)
F = {f[6:-8]: pd.read_parquet(os.path.join(HERE, f)) for f in os.listdir(HERE) if f.startswith("feats_")}
me = F["score"].index
lp = np.log(close.reindex(me))
F["pt_mom3"] = np.log1p(F["upside"]) - np.log1p(F["upside"].shift(3)) + lp - lp.shift(3)
F["log_cov"] = np.log1p(F["n_rate"])
mem_me = member.reindex(me).fillna(False)
M = ret.where(member).mean(axis=1).fillna(0.0)
beta = ret.rolling(252, min_periods=200).cov(M).div(M.rolling(252, min_periods=200).var(), axis=0)
mw = member.astype(float); mw = mw.div(mw.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
rows = []

def hedge(w_me):
    """beta hedge with the EW member basket, set at the rebalance close."""
    b = (w_me * beta.reindex(me).fillna(1.0)).sum(axis=1)
    return w_me - mw.reindex(me).mul(b, axis=0)

def run(w_me, name, extra=None):
    wd = w_me.reindex(close.index).ffill().fillna(0.0).loc["2012-07-01":]
    net, st = xs_backtest(wd, ret.loc["2012-07-01":], cost_bps=5.0, name=name)
    r = splits_row(net, st); r["sig"] = name
    if extra: r.update(extra)
    rows.append(r); return net

# (a)
for k in ["buy_frac", "score", "log_cov", "pt_mom3", "upside"]:
    s = F[k]; mask = mem_me & s.notna() & (F["n_rate"] >= 3)
    z = sector_z(s.where(mask), sector, mask)
    for kb in ["linear", "quintile"]:
        w = book_weights(z, mask & z.notna(), kind=kb)
        run(hedge(w), f"{k}_{kb}_bh")

# (b) initiation at Buy: long ticker, short its sector EW, from reaction close for H bars
d = load_actions(); tix = {t: i for i, t in enumerate(close.columns)}
d = d[d.ticker.isin(tix)].copy()
d["day"] = pd.DatetimeIndex(to_session(d["cal_day"], close.index).values)
d = d.dropna(subset=["day"])
d["score"] = grade_score(d.to_grade)
sec = sector.reindex(close.columns).fillna("UNK")
secw = {}
for s_, cols in sec.groupby(sec).groups.items():
    m = member[list(cols)].astype(float); secw[s_] = m.div(m.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
for cat, sel in [("init_buy", (d.action == "init") & (d.score == 1)), ("up", d.action == "up"), ("down_short", d.action == "down")]:
    ev = d[sel].drop_duplicates(["ticker", "day"])
    E = pd.DataFrame(0.0, index=close.index, columns=close.columns)
    for t, day in zip(ev.ticker, ev.day):
        E.at[day, t] += 1.0
    E = E.where(member, 0.0)
    for H in [5, 21, 42]:
        A = E.rolling(H, min_periods=1).sum()          # active events (entered at close of day, held H bars)
        sgn = -1.0 if cat == "down_short" else 1.0
        w = sgn * A * 0.01                              # 1 % of capital per active event
        h = pd.DataFrame(0.0, index=close.index, columns=close.columns)
        for s_, cols in sec.groupby(sec).groups.items():
            cols = list(cols); expo = w[cols].sum(axis=1)
            h[cols] = -secw[s_].mul(expo, axis=0)
        W = w + h
        wd = W.loc["2012-07-01":]
        net, st = xs_backtest(wd, ret.loc["2012-07-01":], cost_bps=5.0, name=f"{cat}_H{H}")
        r = splits_row(net, st); r["sig"] = f"evt_{cat}_H{H}"; r["avg_gross"] = st["AvgGross"]; rows.append(r)

# (c) residual momentum x revisions: RM monthly score among names with pt_mom3 in top half vs bottom half
rm = load(os.path.join(U, "residual-momentum", "strategy.py"))
X = rm._panel_inputs()
Wrm = rm.residual_momentum_weights(X, hedge=None, vol_manage=False)
wrm = Wrm.reindex(me)
pm = F["pt_mom3"].where(mem_me)
pr = pm.rank(axis=1, pct=True)
for lab, keep in [("rm_all", pr.notna() | pr.isna()), ("rm_confirm", ((wrm > 0) & (pr > 0.5)) | ((wrm < 0) & (pr < 0.5)))]:
    w = wrm.where(keep, 0.0)
    w = w.sub(w.where(w != 0).mean(axis=1).fillna(0) * 0, axis=0)
    w = w.div(w.abs().sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    run(hedge(w), lab)

out = pd.DataFrame(rows).set_index("sig").round(3)
pd.set_option("display.width", 250)
print(out.to_string())
out.to_csv(os.path.join(HERE, "screen2_results.csv"))
