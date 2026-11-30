"""extreme-move-fade -- 03 sizing fix, both signs.

01/02 scaled the book to 5 % vol with the EWMA of the unit book's own returns. For a
SPARSE signal that is wrong: after a flat spell the EWMA vol is tiny, the scalar hits its
cap, and the next trigger is levered 4x on top of 1/vol sizing (02's k5 th2.5 drew down
-115 %). Here every active pair position carries a FIXED 2 % annual ex-ante vol (EWMA-60
of the pair, known at the previous row); no book-level scalar. Same 9-cell grid, fade and
follow (18 re-evaluations, counted as new trials).
"""
import importlib
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
s1 = importlib.import_module("01_screen")
from fx_panel import ANN, CCYS, backtest, load_px, split_table, usd_per_ccy  # noqa: E402
from macro_data import h10_fx  # noqa: E402
from research_lib import perf_stats  # noqa: E402

RISK = 0.02


def fixed_risk(lvl, k, theta, hold=5, sign=-1.0):
    lp = np.log(lvl)
    vol = lp.diff().ewm(span=60, min_periods=40).std().shift(1)
    z = (lp - lp.shift(k)) / (vol * np.sqrt(k))
    trig = (sign * np.sign(z)).where(z.abs() > theta)
    pos = trig.ffill(limit=hold - 1).fillna(0.0)
    return pos.mul(RISK / (vol * np.sqrt(ANN))).fillna(0.0)


def main():
    px = load_px()
    lvl = usd_per_ccy(px)
    h = h10_fx().loc["1989-01":"2009-12-31"].dropna(how="all").ffill()
    hc = [c for c in CCYS if c != "EUR"]
    rows, nets = [], {}
    for sign, lab in ((-1.0, "fade"), (1.0, "follow")):
        for k in (1, 3, 5):
            for th in (1.5, 2.0, 2.5):
                name = f"{lab}_k{k}_th{th}"
                W = fixed_risk(lvl, k, th, sign=sign)
                net, _, _, st = backtest(W, px, cost=None, name=name)
                t = split_table(net)
                na = s1.h10_net(fixed_risk(h.loc[:"1998-12-31", hc], k, th, sign=sign), h.loc[:"1998-12-31", hc]).loc["1990":]
                nb = s1.h10_net(fixed_risk(h.loc["1998-06-01":], k, th, sign=sign), h.loc["1998-06-01":]).loc["2000":]
                nets[name] = net
                rows.append({"spec": name, "full": t.loc["FULL", "Sharpe"], "IS": t.loc["IS", "Sharpe"],
                             "OOS": t.loc["OOS", "Sharpe"], "t": t.loc["FULL", "t_NW"], "Vol": st["Vol"],
                             "MaxDD": st["MaxDD"], "Turn": st["Turnover_ann"], "Cost_bp": st["CostDrag_bp"],
                             "H10_90_98": perf_stats(na, ann=ANN)["Sharpe"],
                             "H10_00_09": perf_stats(nb, ann=ANN)["Sharpe"]})
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(HERE, "03_fixed_risk.csv"), index=False)
    pd.DataFrame(nets).to_parquet(os.path.join(HERE, "03_fixed_risk_nets.parquet"))
    print(out.round(2).to_string())


if __name__ == "__main__":
    main()
