"""large-cap-blend-v2 -- target weights of the 5-sleeve S&P 500 market-neutral book.

    import sys; sys.path.insert(0, "code/us-large-cap/shared")
    from modload import load
    B2 = load("code/us-large-cap/large-cap-blend-v2/strategy.py")
    X = B2.panel_inputs()          # close/member/sector/rsp + pre-2010 closes + earnings dates
    W = B2.blend_weights(X)        # DataFrame dates x tickers, target weights at each close

W = sum_k MULT[k] * W_k. The four deployed sleeves come unchanged from
large-cap-sleeve-blend/strategy.py (each from its own idea's strategy.py), plus:
    SEAS return-seasonality: same-calendar-month seasonal composite on expected-earnings-month
         names, linear dollar-neutral, gross 1, month-end (return-seasonality/strategy.py)
MULT = inverse IS (2011-17) vol weights x the leverage that puts the IS blend at 10 % vol, fixed on
2011-2017 only (calibrate.py). Same rule as v1; only SEAS is new. Rebalancing: RM/QVC/TXT/SEAS at
the last NYSE session of each month (hedges / vol scale per their own rules), REC on event days.

Data refresh before each close: everything large-cap-sleeve-blend needs (see its docstring) plus
    python code/us-large-cap/shared/fetch_earnings.py <tickers>   # earnings dates (quarterly is enough)
data/SP500_close_pre2010.parquet (fetch_pre2010.py) is static.
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
U = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(U, "shared"))
from modload import load

MULT = {"RM": 0.418, "QVC": 2.266, "TXT": 2.436, "REC": 1.107, "SEAS": 0.752}

_v1 = load(os.path.join(U, "large-cap-sleeve-blend", "strategy.py"))
_seas = load(os.path.join(U, "return-seasonality", "strategy.py"))


def panel_inputs():
    X = _v1.panel_inputs()
    from research_lib import DATA_DIR
    X["pre_close"] = pd.read_parquet(_seas.PRE)
    X["earnings"] = pd.read_parquet(_seas.EARN)[["ticker", "date"]]
    return X


def sleeve_weights(X, start="2011-01-01"):
    S = _v1.sleeve_weights(X, start)
    S["SEAS"] = _seas.seasonal_weights(X, start=start)
    return S


def blend_weights(X, mult=MULT, start="2011-01-01", return_sleeves=False):
    S = sleeve_weights(X, start)
    cols = sorted(set().union(*[S[k].columns for k in mult]))
    idx = S["RM"].index
    W = sum(S[k].reindex(index=idx, columns=cols).fillna(0.0) * v for k, v in mult.items())
    return (W, S) if return_sleeves else W


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(U, "quality-value-composite"))
    from xs_lib import xs_backtest
    from common import splits_row
    X = panel_inputs()
    W = blend_weights(X)
    ret = X["close"].pct_change(fill_method=None).reindex(columns=W.columns).loc[W.index[0]:]
    net, st = xs_backtest(W, ret, cost_bps=5.0)
    print("v2 blend 5 bp:", {k: round(v, 3) for k, v in splits_row(net, st).items()},
          "avg gross %.2f max gross %.2f" % (st["AvgGross"], W.abs().sum(axis=1).max()))
    print("latest target gross %.2f, net %.3f, names %d" % (W.iloc[-1].abs().sum(), W.iloc[-1].sum(), (W.iloc[-1] != 0).sum()))
