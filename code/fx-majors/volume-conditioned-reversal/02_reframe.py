"""volume-conditioned-reversal -- 02 re-framings, declared after 01.

01: the volume interaction has the paper's sign in 2010-19 (t +2.6) and the opposite
sign in 2020-26 (t -2.6); every book is cost-bound (gross <= 0.66 at 330-510 turnover).
Two re-framings, 4 configurations, G7:
  R1  liquidity shock instead of volume: fade a move only when the 00:00 UTC half-spread
      at that print is above its trailing 20-row mean (a liquidity-driven move), raw and
      EWMA-3 smoothed.
  R2  slower book to cut the cost: unconditional reversal (C0) and the walk-forward model
      (V3) with unit weights smoothed by EWMA span 10 (about a 2-week horizon).
"""
import importlib
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
s1 = importlib.import_module("01_screen")
from panel import G7, abnormal_volume, load_panel  # noqa: E402
from research_lib import perf_stats  # noqa: E402
from fx_panel import ANN  # noqa: E402


def main():
    P = load_panel(G7)
    ret, vol, hs = P["ret"], P["vol"], P["hs"]
    z = s1.zret(ret)
    lhs = np.log(hs.where(hs > 0))
    shock = lhs - lhs.shift(1).rolling(20, min_periods=10).mean()
    av = abnormal_volume(vol)
    avn = (av / av.rolling(252, min_periods=60).std().shift(1)).clip(-3, 3)
    s3, _ = s1.walk_forward(z, avn)
    books = {"R1_spreadshock_raw": s1.unit((-z).where(shock > 0, 0.0)),
             "R1_spreadshock_sm3": s1.unit((-z).where(shock > 0, 0.0)).ewm(span=3).mean(),
             "R2_C0_sm10": s1.unit(-z).ewm(span=10).mean(),
             "R2_V3_sm10": s1.unit(s3).ewm(span=10).mean()}
    rows = []
    for name, Wu in books.items():
        net, W, turn, cost = s1.run_book(Wu, ret, hs)
        rows.append({"spec": name, **{k: round(v, 3) for k, v in s1.split3(net).items()},
                     "Turn": round(turn.sum() / (len(turn) / ANN), 1),
                     "Cost_bp": round(cost.sum() / (len(cost) / ANN) * 1e4, 1),
                     "Gross": round(perf_stats(net + cost.reindex(net.index).fillna(0), ann=ANN)["Sharpe"], 3)})
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(HERE, "02_reframe.csv"), index=False)
    print(out.to_string())


if __name__ == "__main__":
    main()
