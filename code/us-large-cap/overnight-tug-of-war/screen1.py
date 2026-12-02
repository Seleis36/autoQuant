"""Screen 1: overnight / intraday return decomposition signals, monthly cross-section.
ON_t = open_t / close_{t-1} - 1 ; ID_t = close_t / open_t - 1 (auto-adjusted OHLC).
Signals at month-end t (window W sessions):
  nr_freq    share of days with ON>0 and ID<0 (Akbas-Boehmer-Jiang-Koch 2022 'tug of war')
  ab_nr      nr_freq(21) - nr_freq(252)  (abnormal)
  pr_freq    share of days with ON<0 and ID>0 (the opposite pattern)
  on_1m / id_1m / on_12m / id_12m   cumulative log returns (Lou-Polk-Skouras 2019)
  tug_1m     on_1m - id_1m
Books: sector-neutral quintile and linear, optional EW beta hedge, monthly, 5 bp/side.
IS 2011-2017 / OOS 2018-2026."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); U = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(U, "shared")); sys.path.insert(0, os.path.join(U, "..", "shared"))
sys.path.insert(0, os.path.join(U, "quality-value-composite"))
from panel import load_panel
from trading_calendar import month_end_sessions
from common import sector_map, sector_z, book_weights, splits_row
from xs_lib import xs_backtest, ic_series

P = load_panel()
close, opn, member = P["close"], P["open"], P["member"]
sector = sector_map(P)
ret = close.pct_change(fill_method=None)
on = (opn / close.shift(1) - 1)
idr = (close / opn - 1)
bad = (on.abs() > 0.4) | (idr.abs() > 0.4) | (opn <= 0)
on = on.where(~bad); idr = idr.where(~bad)
print("share of days with open == prev close (stale opens):", float(((opn - close.shift(1)).abs() < 1e-9).where(member).stack().mean()))
yr = on.where(member).abs().groupby(on.index.year).median().median(axis=1)
print("median |ON| by year:", yr.round(4).to_dict())
me = month_end_sessions(close.index)
lon, lid = np.log1p(on), np.log1p(idr)
W = 21
S = {}
nrd = ((on > 0) & (idr < 0)).astype(float).where(on.notna() & idr.notna())
prd = ((on < 0) & (idr > 0)).astype(float).where(on.notna() & idr.notna())
S["nr_freq"] = nrd.rolling(W, min_periods=15).mean()
S["ab_nr"] = S["nr_freq"] - nrd.rolling(252, min_periods=150).mean()
S["pr_freq"] = prd.rolling(W, min_periods=15).mean()
S["nr_minus_pr"] = S["nr_freq"] - S["pr_freq"]
S["on_1m"] = lon.rolling(W, min_periods=15).sum()
S["id_1m"] = lid.rolling(W, min_periods=15).sum()
S["tug_1m"] = S["on_1m"] - S["id_1m"]
S["on_12m"] = lon.rolling(252, min_periods=200).sum()
S["id_12m"] = lid.rolling(252, min_periods=200).sum()
S["on12_skip1"] = lon.rolling(231, min_periods=180).sum().shift(21)
S["neg_id_1m"] = -S["id_1m"]
mem_me = member.reindex(me).fillna(False)
c_me = close.reindex(me)
fwd = c_me.shift(-1) / c_me - 1
sec = sector.reindex(close.columns).fillna("UNK")
fwd_res = fwd.where(mem_me)
for _, cols in sec.groupby(sec).groups.items():
    cols = list(cols); fwd_res[cols] = fwd_res[cols].sub(fwd_res[cols].mean(axis=1), axis=0)
M = ret.where(member).mean(axis=1).fillna(0.0)
beta = ret.rolling(252, min_periods=200).cov(M).div(M.rolling(252, min_periods=200).var(), axis=0)
mw = member.astype(float); mw = mw.div(mw.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
def hedge(w):
    b = (w * beta.reindex(w.index).fillna(1.0)).sum(axis=1)
    return w - mw.reindex(w.index).mul(b, axis=0)
rows = []
for k, s in S.items():
    s = s.reindex(me)
    mask = mem_me & s.notna()
    z = sector_z(s, sector, mask)
    ic = ic_series(z, fwd_res, mask).loc["2011":].dropna()
    for kb, bh in [("quintile", False), ("linear", False), ("linear", True)]:
        w = book_weights(z, mask & z.notna(), kind=kb)
        if bh: w = hedge(w)
        wd = w.reindex(close.index).ffill().fillna(0.0).loc["2011-01-01":]
        net, st = xs_backtest(wd, ret.loc["2011-01-01":], cost_bps=5.0)
        r = splits_row(net, st)
        rows.append({"sig": k, "book": kb + ("_bh" if bh else ""), "IC": ic.mean(), "IC_t": ic.mean() / ic.std() * np.sqrt(len(ic)),
                     "IC_IS": ic.loc[:"2017"].mean(), "IC_OOS": ic.loc["2018":].mean(), "gross": r["gross"],
                     "Sh_full": r["FULL"], "Sh_IS": r["IS"], "Sh_OOS": r["OOS"], "turn": r["turn"]})
        net.to_frame().to_parquet(os.path.join(HERE, f"nets_s1_{k}_{kb}{'_bh' if bh else ''}.parquet"))
out = pd.DataFrame(rows).round(3)
pd.set_option("display.width", 250)
print(out.to_string())
out.to_csv(os.path.join(HERE, "screen1_results.csv"), index=False)
