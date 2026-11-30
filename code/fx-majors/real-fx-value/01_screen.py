"""real-fx-value -- 01 screen. Written before the first run; variants fixed here.

Hypothesis (Asness-Moskowitz-Pedersen 2013; Menkhoff-Sarno-Schmeling-Schrimpf RFS 2017):
currencies that are cheap in real terms (CPI-deflated) appreciate over the following
months as purchasing-power deviations decay. Spot is the channel value pays through, so
the sim book's missing carry accrual does not remove it (unlike carry).

Measure: BIS real effective exchange rate (CPI-based, narrow 27-economy basket, 1964+),
x = log REER. Observation month M is used only from the first rebalance after the END of
M+1 (published mid-M+1). Rebalance on the FIRST row of each calendar month; hold a month.

Pre-declared variants (signal -> demeaned across the cross-section, sum|w| = 1, 5 % vol):
  P    V10   -(x - mean of x over the trailing 120 months)            <- primary
  A1   V5    -(x - trailing 60-month mean)
  A2   AMP5  -(x_t - x_{t-60})                     5-year real change
  A3   V10n  P on the NOMINAL EER (does CPI deflation matter?)
  A4   V10b  P on the BROAD basket (1994+, so signals from 2004)
  A5   P with rank weights
Universes: G8 (USD + 7, USD gets its own weight -> the book can carry a net dollar
position) primary; X7 (the 7 non-USD currencies demeaned -> USD-neutral) secondary.

Samples: `=X` 2010-2026 daily at the measured 00:00 UTC half-spread (IS 2010-19 / OOS
2020-26, fixed for all fx-majors work); Fed H.10 noon rates 1986-2009 (all eight
currencies floating; EUR only from 1999, the cross-section is 7 before that), 1 bp/side.
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "shared"))
from fx_panel import ANN, CCYS, backtest, load_px, split_table, vol_scale  # noqa: E402
from fetch_bis_eer import bis_eer  # noqa: E402
from macro_data import h10_fx  # noqa: E402
from research_lib import perf_stats  # noqa: E402

G8 = ["USD"] + CCYS


def avail_monthly(m):
    """Observation month M -> usable from the first day of M+2."""
    m = m.copy()
    m.index = (m.index.to_period("M") + 2).to_timestamp()
    return m


def signal_m(kind="V10", basket="RN"):
    x = np.log(bis_eer(basket[0], basket[1])[G8])
    if kind == "V10":
        s = -(x - x.rolling(120, min_periods=120).mean())
    elif kind == "V5":
        s = -(x - x.rolling(60, min_periods=60).mean())
    elif kind == "AMP5":
        s = -(x - x.shift(60))
    else:
        raise ValueError(kind)
    return avail_monthly(s)


def xs_weights(sig, univ="G8", rank=False, drop=()):
    s = sig[G8] if univ == "G8" else sig[CCYS]
    s = s.drop(columns=[c for c in drop if c in s.columns])
    if rank:
        s = s.rank(axis=1)
    s = s.sub(s.mean(axis=1), axis=0)
    w = s.div(s.abs().sum(axis=1), axis=0)
    return w.reindex(columns=CCYS).fillna(0.0)   # weights vs USD; in G8 the USD leg is -sum


def first_rows(idx):
    s = pd.Series(idx, index=idx)
    return s.groupby(idx.to_period("M")).transform("min").eq(s)


def on_rows(wm, idx):
    """Monthly weights (stamped month start) -> daily rows, changed on the first row of
    each month and held."""
    fr = first_rows(idx)
    w = wm.reindex(wm.index.union(idx)).ffill().reindex(idx)
    w[~fr.values] = np.nan
    return w.ffill().fillna(0.0)


def h10_backtest(Wc, fx, cost_bp=1.0, target=0.05):
    r = fx.pct_change().fillna(0.0)
    W = Wc.reindex(fx.index).fillna(0.0)
    g = (W.shift(1).fillna(0.0) * r).sum(axis=1)
    v = g.ewm(halflife=60, min_periods=40).std() * np.sqrt(ANN)
    k = (target / v).clip(upper=3.0).fillna(0.0)
    fr = first_rows(fx.index)
    k = k.where(fr.values).ffill().fillna(0.0)          # re-set at the monthly rebalance
    W = W.mul(k, axis=0)
    we = W.shift(1).fillna(0.0)
    turn = (we - we.shift(1).fillna(0.0)).abs().sum(axis=1)
    return (we * r).sum(axis=1) - turn * cost_bp / 1e4, turn


def main():
    px = load_px()
    h10 = h10_fx().loc["1985-06":"2009-12-31"].dropna(how="all").ffill()
    cot = pd.read_parquet(os.path.join(HERE, "..", "cot-positioning", "05_final_returns.parquet"))["net"]
    specs = [("P_V10", "V10", "RN", False), ("A1_V5", "V5", "RN", False),
             ("A2_AMP5", "AMP5", "RN", False), ("A3_V10nom", "V10", "NN", False),
             ("A4_V10broad", "V10", "RB", False), ("A5_V10rank", "V10", "RN", True)]
    rows = []
    for name, kind, bk, rank in specs:
        sig = signal_m(kind, bk)
        for univ in ("G8", "X7"):
            wm = xs_weights(sig, univ, rank).dropna(how="all")
            # --- =X 2010-2026, measured costs, 5 % vol (vol scalar re-set monthly)
            W = on_rows(wm, px.index)
            Wv = vol_scale(W, px, target=0.05, halflife=60)
            fr = first_rows(px.index)
            kk = (Wv.abs().sum(axis=1) / W.abs().sum(axis=1).replace(0, np.nan)).where(fr.values).ffill().fillna(0.0)
            Wv = W.mul(kk, axis=0)
            net, gross, turn, st = backtest(Wv, px, cost=None, name=name)
            t = split_table(net)
            # --- H.10 1986-2009
            fx = h10
            wpre = xs_weights(sig, univ, rank, drop=("EUR",)).dropna(how="all")
            wmh = pd.concat([wpre.loc[:"1998-12-31"], wm.loc["1999-01-01":]])
            Wh = on_rows(wmh, fx.index)
            nh, _ = h10_backtest(Wh, fx)
            nh = nh.loc["1986":]
            rho = net.corr(cot.reindex(net.index))
            rows.append({"spec": name, "univ": univ,
                         "FX_full": t.loc["FULL", "Sharpe"], "FX_IS": t.loc["IS", "Sharpe"],
                         "FX_OOS": t.loc["OOS", "Sharpe"], "t": t.loc["FULL", "t_NW"],
                         "MaxDD": st["MaxDD"], "Turn": st["Turnover_ann"], "Cost_bp": st["CostDrag_bp"],
                         "H10_86_99": perf_stats(nh.loc[:"1999"], ann=ANN)["Sharpe"],
                         "H10_00_09": perf_stats(nh.loc["2000":], ann=ANN)["Sharpe"],
                         "rho_COT": rho})
            print(rows[-1], flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(HERE, "01_screen.csv"), index=False)
    print(out.round(2).to_string())


if __name__ == "__main__":
    main()
