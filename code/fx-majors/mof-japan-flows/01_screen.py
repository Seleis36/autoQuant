"""mof-japan-flows -- 01 screen. Hypotheses and grid fixed before the first run.

Idea. Japan's designated major investors (banks, lifers, pension-linked trust banks,
investment trusts) move tens of trillions of yen a year across the border. Their weekly
net flows, published by the MoF on the 4th business day of the next week, are the most
direct free measure of portfolio flow in any G10 currency. Flows are persistent and
their price impact is slow (Froot-Ramadorai 2005: flows predict currency returns
positively at short horizons), so:
  H1 (flow continuation): net portfolio INFLOW into Japan -> JPY appreciates next week(s).
     F1 net LT inflow = (in_eq + in_ltd) - (out_eq + out_ltd)          sign +
     F2 residents' net foreign LT-bond purchases (out_ltd)               sign - (outflow)
     F3 residents' net foreign equity purchases (out_eq, toshin/NISA)    sign -
     F4 non-residents' net Japanese equity purchases (in_eq)             sign +
  H1r (rival): the flow is already in the price; fade it.
Signal: z (156-week window) of the 1-week or 4-week sum; weight on JPY = clip(z/2, +-1)
x 5 % / EWMA-60 JPY vol (fixed ex-ante risk, no book scalar). Week ending Saturday S is
used from the first =X row on/after Monday S+9 (release Thu S+5 08:50 JST, holiday
slips covered), held one week. Measured 00:00 UTC half-spreads.
Grid: F1-F4 x {1w, 4w} on USDJPY = 8 (primary F1 4w), + F1 4w as JPY vs an equal-weight
basket of the other 7 G8 currencies = 9. `=X` 2010-26 (IS 2010-19 / OOS 2020-26); H.10 2005-09.
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "shared"))
sys.path.insert(0, HERE)
from fx_panel import ANN, CCYS, backtest, load_px, split_table, usd_per_ccy  # noqa: E402
from macro_data import h10_fx  # noqa: E402
from research_lib import perf_stats  # noqa: E402
from fetch_mof import fetch  # noqa: E402

MEAS = {"F1": (lambda d: d.in_eq + d.in_ltd - d.out_eq - d.out_ltd, 1.0),
        "F2": (lambda d: d.out_ltd, -1.0), "F3": (lambda d: d.out_eq, -1.0),
        "F4": (lambda d: d.in_eq, 1.0)}


def zs(x, win=156, minp=52):
    return (x - x.rolling(win, min_periods=minp).mean()) / x.rolling(win, min_periods=minp).std()


def signal_rows(d, meas, h, idx, avail_days=9):
    f, sg = MEAS[meas]
    x = f(d).rolling(h).sum()
    s = (sg * zs(x) / 2).clip(-1, 1)
    s.index = s.index + pd.Timedelta(days=avail_days)
    rows = pd.Series(idx, index=idx)
    first = rows.groupby(idx.to_period("W-SUN")).transform("min").eq(rows).values
    v = s.reindex(s.index.union(idx)).ffill().reindex(idx)
    return v.where(first).ffill()


def book(sig, lvl, basket=False, risk=0.05):
    r = lvl.pct_change(fill_method=None)
    W = pd.DataFrame(0.0, index=lvl.index, columns=lvl.columns)
    if basket:
        others = [c for c in lvl.columns if c != "JPY"]
        rel = r["JPY"] - r[others].sum(axis=1) / (len(others) + 1)     # vs G8 ex JPY incl. USD
        vol = rel.ewm(span=60, min_periods=40).std() * np.sqrt(ANN)
        w = (sig * risk / vol).fillna(0.0)
        W["JPY"] = w
        for c in others:
            W[c] = -w / (len(others) + 1)
    else:
        vol = r["JPY"].ewm(span=60, min_periods=40).std() * np.sqrt(ANN)
        W["JPY"] = (sig * risk / vol).fillna(0.0)
    return W


def h10_net(W, lvl, cost_bp=1.0):
    r = lvl.pct_change(fill_method=None).fillna(0.0)
    we = W.shift(1).fillna(0.0)
    turn = (we - we.shift(1).fillna(0.0)).abs().sum(axis=1)
    return (we * r).sum(axis=1) - turn * cost_bp / 1e4


def main():
    d = fetch()
    px = load_px()
    lvl = usd_per_ccy(px)
    h = h10_fx().loc["2005-01":"2009-12-31"].dropna(how="all").ffill()
    cot = pd.read_parquet(os.path.join(HERE, "..", "cot-positioning", "05_final_returns.parquet"))["net"]
    rows, nets = [], {}
    grid = [("F1", 4, False)] + [(m, k, False) for m in MEAS for k in (1, 4) if (m, k) != ("F1", 4)] + [("F1", 4, True)]
    for meas, k, basket in grid:
        name = f"{meas}_{k}w" + ("_basket" if basket else "")
        W = book(signal_rows(d, meas, k, lvl.index), lvl, basket)
        net, _, _, st = backtest(W, px, cost=None, name=name)
        t = split_table(net)
        nh = h10_net(book(signal_rows(d, meas, k, h.index), h, basket), h).loc["2006":]
        nets[name] = net
        rows.append({"spec": name, "full": t.loc["FULL", "Sharpe"], "IS": t.loc["IS", "Sharpe"],
                     "OOS": t.loc["OOS", "Sharpe"], "t": t.loc["FULL", "t_NW"], "Vol": st["Vol"],
                     "MaxDD": st["MaxDD"], "Turn": st["Turnover_ann"], "Cost_bp": st["CostDrag_bp"],
                     "H10_06_09": perf_stats(nh, ann=ANN)["Sharpe"],
                     "rho_COT": net.corr(cot.reindex(net.index))})
        print({kk: (round(v, 2) if isinstance(v, float) else v) for kk, v in rows[-1].items()}, flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(HERE, "01_screen.csv"), index=False)
    pd.DataFrame(nets).to_parquet(os.path.join(HERE, "01_screen_nets.parquet"))
    print(out.round(2).to_string())


if __name__ == "__main__":
    main()
