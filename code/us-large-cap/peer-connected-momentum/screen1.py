"""Screen 1: correlation-peer return signals (month-end, monthly books, 5 bp/side).
  peer_1m      mean past-21-session return of the K correlation peers (connected-firm momentum)
  peer_m_own   peer_1m - own 1m return (Chen-Chen-Chen-Li 2019 pairs: long laggards vs peers)
  peer_12_1    mean 12-1 momentum of the peers
  peer_1m_x    peers from OTHER sectors only (cross-industry links)
Sector-neutral z, linear and quintile books, EW beta hedge on linear. IS 2012-2017 / OOS 2018+."""
import os, sys, pickle
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); U = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(U, "shared")); sys.path.insert(0, os.path.join(U, "..", "shared"))
sys.path.insert(0, os.path.join(U, "quality-value-composite"))
from panel import load_panel
from common import sector_map, sector_z, book_weights, splits_row
from xs_lib import xs_backtest, ic_series

P = load_panel(); close, member = P["close"], P["member"]; sector = sector_map(P)
ret = close.pct_change(fill_method=None)
r1 = close / close.shift(21) - 1
r12 = close.shift(21) / close.shift(252) - 1
def peer_avg(sig, peers):
    out = pd.DataFrame(np.nan, index=list(peers.keys()), columns=close.columns)
    for t, d in peers.items():
        row = sig.loc[t]
        out.loc[t, list(d.keys())] = [row.reindex(v).mean() for v in d.values()]
    return out
PE = {f"{k}_{s}": pickle.load(open(os.path.join(HERE, f"peers_{k}_{s}.pkl"), "rb")) for k in [10, 25] for s in ["all", "xsec"]}
me = pd.DatetimeIndex(sorted(PE["10_all"].keys()))
S = {}
for key, pe in PE.items():
    S[f"peer_1m_{key}"] = peer_avg(r1, pe)
    S[f"peer_m_own_{key}"] = S[f"peer_1m_{key}"] - r1.reindex(me)
    if key.endswith("all"):
        S[f"peer_12_1_{key}"] = peer_avg(r12, pe)
mem_me = member.reindex(me).fillna(False)
c_me = close.reindex(me); fwd = c_me.shift(-1) / c_me - 1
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
    mask = mem_me & s.notna()
    z = sector_z(s, sector, mask)
    ic = ic_series(z, fwd_res, mask).dropna()
    for kb, bh in [("linear", False), ("linear", True), ("quintile", False)]:
        w = book_weights(z, mask & z.notna(), kind=kb)
        if bh: w = hedge(w)
        wd = w.reindex(close.index).ffill().fillna(0.0).loc[me[0]:]
        net, st = xs_backtest(wd, ret.loc[me[0]:], cost_bps=5.0)
        r = splits_row(net, st)
        rows.append({"sig": k, "book": kb + ("_bh" if bh else ""), "IC": ic.mean(), "IC_t": ic.mean() / ic.std() * np.sqrt(len(ic)),
                     "IC_IS": ic.loc[:"2017"].mean(), "IC_OOS": ic.loc["2018":].mean(), "gross": r["gross"],
                     "Sh_full": r["FULL"], "Sh_IS": r["IS"], "Sh_OOS": r["OOS"], "turn": r["turn"]})
        net.to_frame().to_parquet(os.path.join(HERE, f"nets_s1_{k}_{kb}{'_bh' if bh else ''}.parquet"))
out = pd.DataFrame(rows).round(3)
pd.set_option("display.width", 250)
print(out.to_string())
out.to_csv(os.path.join(HERE, "screen1_results.csv"), index=False)
