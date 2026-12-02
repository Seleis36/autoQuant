"""Screen 1: monthly cross-sectional rank IC and sector-neutral quintile books for the
analyst-consensus features (feats_*.parquet). IS 2012-07..2017-12, OOS 2018-01..2026."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ard_common import *
from panel import load_panel
sys.path.insert(0, os.path.join(U, "quality-value-composite"))
from common import sector_map, sector_z, book_weights, hold_monthly, splits_row
from xs_lib import xs_backtest, ic_series

P = load_panel()
close, member = P["close"], P["member"]
sector = sector_map(P)
ret = close.pct_change(fill_method=None)
F = {f[6:-8]: pd.read_parquet(os.path.join(HERE, f)) for f in os.listdir(HERE) if f.startswith("feats_")}
me = F["score"].index
# derived signals
lp = np.log(close.reindex(me))
F["pt_mom1"] = np.log1p(F["upside"]) - np.log1p(F["upside"].shift(1)) + lp - lp.shift(1)
F["pt_mom3"] = np.log1p(F["upside"]) - np.log1p(F["upside"].shift(3)) + lp - lp.shift(3)
F["d_score3"] = F["score"] - F["score"].shift(3)
F["d_buy3"] = F["buy_frac"] - F["buy_frac"].shift(3)
F["neg_disp"] = -F["pt_disp"]
F["neg_upside"] = -F["upside"]
F["log_cov"] = np.log1p(F["n_rate"])
F["act_intensity"] = F["n_act"] / F["n_rate"].clip(lower=1)
# forward month sector-residual return (members at t)
mem_me = member.reindex(me).fillna(False)
pos = close.index.searchsorted(me)
fwd = (close.shift(-1).reindex(me).values * 0)  # placeholder
c_me = close.reindex(me)
fwd = c_me.shift(-1) / c_me - 1
fwd_res = fwd.where(mem_me)
sec = sector.reindex(close.columns).fillna("UNK")
for _, cols in sec.groupby(sec).groups.items():
    cols = list(cols); fwd_res[cols] = fwd_res[cols].sub(fwd_res[cols].mean(axis=1), axis=0)

rows = []
rebal = me
for k, s in sorted(F.items()):
    mask = mem_me & s.notna() & (F["n_rate"] >= 3)
    z = sector_z(s.where(mask), sector, mask)
    ic = ic_series(z, fwd_res, mask).dropna()
    isic, oosic = ic.loc[:"2017"], ic.loc["2018":]
    w = book_weights(z, mask & z.notna(), kind="quintile")
    wd = hold_monthly(w.reindex(close.index).ffill(), rebal).loc["2012-07-01":]
    wd = w.reindex(close.index, method=None)
    wd = w.reindex(close.index).ffill().fillna(0.0).loc["2012-07-01":]
    net, st = xs_backtest(wd, ret.loc["2012-07-01":], cost_bps=5.0, name=k)
    r = splits_row(net, st)
    rows.append({"sig": k, "N": int(mask.sum(axis=1).median()), "IC": ic.mean(), "IC_t": ic.mean() / ic.std() * np.sqrt(len(ic)),
                 "IC_IS": isic.mean(), "IC_OOS": oosic.mean(), "Sh_full": r["FULL"], "Sh_IS": r["IS"], "Sh_OOS": r["OOS"],
                 "gross": r["gross"], "turn": r["turn"]})
    net.to_frame().to_parquet(os.path.join(HERE, f"nets_s1_{k}.parquet"))
out = pd.DataFrame(rows).set_index("sig").round(3)
pd.set_option("display.width", 250)
print(out.sort_values("IC_t").to_string())
out.to_csv(os.path.join(HERE, "screen1_results.csv"))
