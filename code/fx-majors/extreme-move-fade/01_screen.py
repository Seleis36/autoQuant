"""extreme-move-fade -- 01 screen. Hypotheses and grid fixed before the first run.

Idea. Dealers absorb large one-sided customer flow and lay the inventory off over the
following days at a concession (Krohn-Mueller-Whelan 2021 document dealer-inventory
reversals around the fixes; Glebkin's dealer-heterogeneity model). At daily frequency
this predicts that unusually large, vol-normalised multi-day moves in a pair partially
reverse over the next week. The earlier fx-majors screens tested unconditional 1-10 day
reversal of the dollar basket (dead) and cross-sectional 1-day reversal (gross 0.48, cost
killed at 2 bp), but never the time-series fade of EXTREME moves per pair, which trades
rarely and so is cheap.

Signal per currency vs USD (7 pairs): z = k-row log change / (EWMA(60) daily vol, known
at the previous row x sqrt(k)). When |z| > theta, take -sign(z) and hold h = 5 rows (a new
trigger restarts the clock). Pairs equal risk (each pair position / its EWMA vol), book at
5 % vol (EWMA 126d of the unit book). Measured 00:00 UTC half-spreads.
Grid: k {1, 3, 5} x theta {1.5, 2.0, 2.5} = 9; primary k = 3, theta = 2.0.
+1 declared conditioning variant: the primary only when VIX (previous US close) is below
its trailing 252-day median (liquidity shocks in calm markets revert; in stress, trend).
Samples: `=X` 2010-26 (IS 2010-19 / OOS 2020-26); Fed H.10 1990-2009 at 1 bp.
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "shared"))
from fx_panel import ANN, CCYS, backtest, lag_to_fx, load_px, split_table, usd_per_ccy  # noqa: E402
from macro_data import h10_fx  # noqa: E402
from research_lib import load_series, perf_stats  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))


def positions(lvl, k, theta, hold=5, gate=None):
    lp = np.log(lvl)
    r1 = lp.diff()
    vol = r1.ewm(span=60, min_periods=40).std().shift(1)
    z = (lp - lp.shift(k)) / (vol * np.sqrt(k))
    trig = (-np.sign(z)).where(z.abs() > theta)
    if gate is not None:
        trig = trig.where(np.repeat(gate.reindex(lvl.index).fillna(False).values[:, None], trig.shape[1], axis=1))
    pos = trig.ffill(limit=hold - 1).fillna(0.0)
    return pos.div(vol * np.sqrt(ANN), axis=0).fillna(0.0)       # equal risk per pair


def scale(Wc, lvl, target=0.05, halflife=126, cap=4.0):
    r = lvl.pct_change(fill_method=None).fillna(0.0)
    g = (Wc.shift(1).fillna(0.0) * r).sum(axis=1)
    v = g.ewm(halflife=halflife, min_periods=60).std() * np.sqrt(ANN)
    return Wc.mul((target / v).clip(upper=cap).fillna(0.0), axis=0)


def h10_net(W, lvl, cost_bp=1.0):
    r = lvl.pct_change(fill_method=None).fillna(0.0)
    we = W.shift(1).fillna(0.0)
    turn = (we - we.shift(1).fillna(0.0)).abs().sum(axis=1)
    return (we * r).sum(axis=1) - turn * cost_bp / 1e4


def vix_gate():
    v = load_series("^VIX")["Close"]
    vp = pd.read_parquet(os.path.join(REPO, "data", "IDX_VIX_d_pre2010.parquet"))["Close"]
    v = pd.concat([vp, v]).sort_index()
    v = v[~v.index.duplicated(keep="last")]
    return v < v.rolling(252).median()


def main():
    px = load_px()
    lvl = usd_per_ccy(px)
    h = h10_fx().loc["1989-01":"2009-12-31"].dropna(how="all").ffill()
    g = vix_gate()
    gx, gh = lag_to_fx(g.astype(float), lvl.index) > 0.5, lag_to_fx(g.astype(float), h.index) > 0.5
    cot = pd.read_parquet(os.path.join(HERE, "..", "cot-positioning", "05_final_returns.parquet"))["net"]
    rows, nets = [], {}
    grid = [(3, 2.0, None)] + [(k, t, None) for k in (1, 3, 5) for t in (1.5, 2.0, 2.5) if (k, t) != (3, 2.0)] \
        + [(3, 2.0, "vix")]
    for k, th, gate in grid:
        name = f"k{k}_th{th}" + ("_vixcalm" if gate else "")
        W = scale(positions(lvl, k, th, gate=gx if gate else None), lvl)
        net, _, _, st = backtest(W, px, cost=None, name=name)
        t = split_table(net)
        hc = [c for c in CCYS if c != "EUR"]
        Wa = scale(positions(h.loc[:"1998-12-31", hc], k, th, gate=gh if gate else None), h.loc[:"1998-12-31", hc])
        na = h10_net(Wa, h.loc[:"1998-12-31", hc]).loc["1990":]
        Wb = scale(positions(h.loc["1998-06-01":], k, th, gate=gh if gate else None), h.loc["1998-06-01":])
        nb = h10_net(Wb, h.loc["1998-06-01":]).loc["2000":]
        nets[name] = net
        rows.append({"spec": name, "full": t.loc["FULL", "Sharpe"], "IS": t.loc["IS", "Sharpe"],
                     "OOS": t.loc["OOS", "Sharpe"], "t": t.loc["FULL", "t_NW"], "MaxDD": st["MaxDD"],
                     "Turn": st["Turnover_ann"], "Cost_bp": st["CostDrag_bp"],
                     "expo": (W.abs().sum(axis=1) > 0).mean(),
                     "H10_90_98": perf_stats(na, ann=ANN)["Sharpe"], "H10_00_09": perf_stats(nb, ann=ANN)["Sharpe"],
                     "rho_COT": net.corr(cot.reindex(net.index))})
        print({kk: (round(v, 2) if isinstance(v, float) else v) for kk, v in rows[-1].items()}, flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(HERE, "01_screen.csv"), index=False)
    pd.DataFrame(nets).to_parquet(os.path.join(HERE, "01_screen_nets.parquet"))
    print(out.round(2).to_string())


if __name__ == "__main__":
    main()
