"""Screen 1: same-calendar-month return seasonality in S&P 500 names.
Monthly IC + sector-neutral / raw quintile and linear books, 5 bp/side.
IS 2011-01..2017-12 / OOS 2018-01..2026 (as every us-large-cap cycle)."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from rs_common import *
from panel import load_panel
from trading_calendar import month_end_sessions
sys.path.insert(0, os.path.join(U, "quality-value-composite"))
from common import sector_map, sector_z, book_weights, splits_row
from xs_lib import xs_backtest, ic_series, zscore_xs

P = load_panel()
close, member = P["close"], P["member"]
sector = sector_map(P)
ret = close.pct_change(fill_method=None)
rd = daily_returns_long(close)
me_sess = month_end_sessions(close.index)
mret = monthly_returns(rd, None)                     # calendar month-end index
# map calendar month-end -> panel session month-end
cal2sess = pd.Series(me_sess, index=me_sess + pd.offsets.MonthEnd(0))
mem_me = member.reindex(me_sess).fillna(False)
c_me = close.reindex(me_sess)
fwd = c_me.shift(-1) / c_me - 1
sec = sector.reindex(close.columns).fillna("UNK")
fwd_res = fwd.where(mem_me)
for _, cols in sec.groupby(sec).groups.items():
    cols = list(cols); fwd_res[cols] = fwd_res[cols].sub(fwd_res[cols].mean(axis=1), axis=0)

variants = {}
for kind in ["same", "smo"]:
    for Y in [(1, 5), (1, 10), (1, 20), (2, 20), (6, 20)]:
        variants[f"{kind}_y{Y[0]}-{Y[1]}"] = seasonal_signal(mret, years=range(Y[0], Y[1] + 1), min_years=min(5, Y[1] - Y[0] + 1), kind=kind)
rows = []
for k, s in variants.items():
    s = s.reindex(cal2sess.index); s.index = cal2sess.values
    s = s.reindex(me_sess)
    mask = mem_me & s.notna()
    for neutral in ["sector", "none"]:
        z = sector_z(s, sector, mask) if neutral == "sector" else zscore_xs(s, mask)
        target = fwd_res if neutral == "sector" else fwd.where(mem_me)
        ic = ic_series(z, target, mask).loc["2011":].dropna()
        for kb in ["quintile", "linear"]:
            w = book_weights(z, mask & z.notna(), kind=kb)
            wd = w.reindex(close.index).ffill().fillna(0.0).loc["2011-01-01":]
            net, st = xs_backtest(wd, ret.loc["2011-01-01":], cost_bps=5.0, name=k)
            net0, _ = xs_backtest(wd, ret.loc["2011-01-01":], cost_bps=0.0)
            r = splits_row(net, st); r0 = splits_row(net0)
            rows.append({"sig": k, "neutral": neutral, "book": kb, "N": int(mask.sum(axis=1).loc["2011":].median()),
                         "IC": ic.mean(), "IC_t": ic.mean() / ic.std() * np.sqrt(len(ic)),
                         "IC_IS": ic.loc[:"2017"].mean(), "IC_OOS": ic.loc["2018":].mean(),
                         "gross_full": r0["FULL"], "Sh_full": r["FULL"], "Sh_IS": r["IS"], "Sh_OOS": r["OOS"], "turn": r["turn"]})
            net.to_frame().to_parquet(os.path.join(HERE, f"nets_s1_{k}_{neutral}_{kb}.parquet"))
out = pd.DataFrame(rows).round(3)
pd.set_option("display.width", 250)
print(out.to_string())
out.to_csv(os.path.join(HERE, "screen1_results.csv"), index=False)
