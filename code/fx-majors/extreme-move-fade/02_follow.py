"""extreme-move-fade -- 02 the rival sign, declared AFTER 01 rejected the fade.

01 showed the fade losing on H.10 1990-98 and 2000-09 in every cell (-0.1 to -0.67) and
in 2010-19, i.e. extreme vol-normalised moves CONTINUE. This is post hoc: the same grid
with the sign flipped (9 configurations), costs charged again (a flip is not free), and
judged on 2020-26 OOS, which the 01 fade result already showed is the weakest period.
Plus 2 declared refinements of the primary cell (k3 th2.0): hold 10 rows; signal on the
21 crosses as well as the 7 USD pairs (crosses equal risk).
"""
import importlib
import itertools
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


def cross_positions(lvl, k, theta, hold=5):
    """Trigger on each of the 21 crosses a/b; position long/short a vs b, equal risk."""
    lp = np.log(lvl)
    W = pd.DataFrame(0.0, index=lvl.index, columns=lvl.columns)
    for a, b in itertools.combinations(lvl.columns, 2):
        x = lp[a] - lp[b]
        vol = x.diff().ewm(span=60, min_periods=40).std().shift(1)
        z = (x - x.shift(k)) / (vol * np.sqrt(k))
        pos = np.sign(z).where(z.abs() > theta).ffill(limit=hold - 1).fillna(0.0) / (vol * np.sqrt(ANN))
        pos = pos.fillna(0.0)
        W[a] += pos
        W[b] -= pos
    return W


def run(lvl, px, h, fn, name, rows, cot):
    W = s1.scale(fn(lvl), lvl)
    net, _, _, st = backtest(W, px, cost=None, name=name)
    t = split_table(net)
    hc = [c for c in CCYS if c != "EUR"]
    na = s1.h10_net(s1.scale(fn(h.loc[:"1998-12-31", hc]), h.loc[:"1998-12-31", hc]), h.loc[:"1998-12-31", hc]).loc["1990":]
    nb = s1.h10_net(s1.scale(fn(h.loc["1998-06-01":]), h.loc["1998-06-01":]), h.loc["1998-06-01":]).loc["2000":]
    rows.append({"spec": name, "full": t.loc["FULL", "Sharpe"], "IS": t.loc["IS", "Sharpe"],
                 "OOS": t.loc["OOS", "Sharpe"], "t": t.loc["FULL", "t_NW"], "MaxDD": st["MaxDD"],
                 "Turn": st["Turnover_ann"], "Cost_bp": st["CostDrag_bp"],
                 "H10_90_98": perf_stats(na, ann=ANN)["Sharpe"], "H10_00_09": perf_stats(nb, ann=ANN)["Sharpe"],
                 "rho_COT": net.corr(cot.reindex(net.index))})
    print({kk: (round(v, 2) if isinstance(v, float) else v) for kk, v in rows[-1].items()}, flush=True)
    return net


def main():
    px = load_px()
    lvl = usd_per_ccy(px)
    h = h10_fx().loc["1989-01":"2009-12-31"].dropna(how="all").ffill()
    cot = pd.read_parquet(os.path.join(HERE, "..", "cot-positioning", "05_final_returns.parquet"))["net"]
    rows, nets = [], {}
    for k in (1, 3, 5):
        for th in (1.5, 2.0, 2.5):
            fn = lambda L, k=k, th=th: -s1.positions(L, k, th)
            nets[f"follow_k{k}_th{th}"] = run(lvl, px, h, fn, f"follow_k{k}_th{th}", rows, cot)
    nets["follow_k3_th2.0_hold10"] = run(lvl, px, h, lambda L: -s1.positions(L, 3, 2.0, hold=10),
                                         "follow_k3_th2.0_hold10", rows, cot)
    nets["follow_k3_th2.0_crosses"] = run(lvl, px, h, lambda L: cross_positions(L, 3, 2.0),
                                          "follow_k3_th2.0_crosses", rows, cot)
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(HERE, "02_follow.csv"), index=False)
    pd.DataFrame(nets).to_parquet(os.path.join(HERE, "02_follow_nets.parquet"))
    print(out.round(2).to_string())


if __name__ == "__main__":
    main()
