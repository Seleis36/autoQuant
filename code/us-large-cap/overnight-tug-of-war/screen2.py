"""Screen 2 (re-framings): longer windows (63/126 sessions) and earnings-reaction days removed
(+-1 bar around the reaction bar) so that information gaps do not swamp clientele pressure."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "screen1.py")).read()
exec(src.split("W = 21")[0])
from earnings import load_earnings, reaction_day_matrix, window_matrix
R = reaction_day_matrix(load_earnings(), close.index, close.columns)
EW = window_matrix(R, before=1, after=1)
rows = []
mem_me = member.reindex(me).fillna(False)
c_me = close.reindex(me); fwd = c_me.shift(-1) / c_me - 1
sec = sector.reindex(close.columns).fillna("UNK")
fwd_res = fwd.where(mem_me)
for _, cols in sec.groupby(sec).groups.items():
    cols = list(cols); fwd_res[cols] = fwd_res[cols].sub(fwd_res[cols].mean(axis=1), axis=0)
for ex in [False, True]:
    o = on.where(~EW) if ex else on; i_ = idr.where(~EW) if ex else idr
    valid = o.notna() & i_.notna()
    nrd = ((o > 0) & (i_ < 0)).astype(float).where(valid)
    prd = ((o < 0) & (i_ > 0)).astype(float).where(valid)
    for W in [21, 63, 126]:
        mp = int(W * 0.6)
        S = {"nr_freq": nrd.rolling(W, min_periods=mp).mean(), "pr_freq": prd.rolling(W, min_periods=mp).mean(),
             "on_cum": np.log1p(o).rolling(W, min_periods=mp).sum(), "id_cum": np.log1p(i_).rolling(W, min_periods=mp).sum()}
        S["tug"] = S["on_cum"] - S["id_cum"]
        for k, s in S.items():
            s = s.reindex(me); mask = mem_me & s.notna()
            z = sector_z(s, sector, mask)
            ic = ic_series(z, fwd_res, mask).loc["2011":].dropna()
            w = book_weights(z, mask & z.notna(), kind="linear")
            wd = w.reindex(close.index).ffill().fillna(0.0).loc["2011-01-01":]
            net, st = xs_backtest(wd, ret.loc["2011-01-01":], cost_bps=5.0)
            r = splits_row(net, st)
            rows.append({"sig": k, "W": W, "ex_earn": ex, "IC": ic.mean(), "IC_t": ic.mean() / ic.std() * np.sqrt(len(ic)),
                         "IC_IS": ic.loc[:"2017"].mean(), "IC_OOS": ic.loc["2018":].mean(),
                         "Sh_full": r["FULL"], "Sh_IS": r["IS"], "Sh_OOS": r["OOS"], "turn": r["turn"]})
out = pd.DataFrame(rows).round(3)
pd.set_option("display.width", 250)
print(out.sort_values("IC_t").to_string())
out.to_csv(os.path.join(HERE, "screen2_results.csv"), index=False)
