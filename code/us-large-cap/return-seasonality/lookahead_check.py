"""Truncation test: weights computed on data cut at date T must equal full-sample weights at T.
Cuts at month-ends (rebalance) and mid-month dates; earnings rows dated after T are removed."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "shared"))
from modload import load
S = load(os.path.join(HERE, "strategy.py"))
X = S.panel_inputs()
W = S.seasonal_weights(X)
cuts = ["2013-06-28", "2015-11-13", "2018-01-31", "2020-03-16", "2022-09-30", "2024-07-15", "2026-08-31"]
out = []
for c in cuts:
    T = W.index[W.index.searchsorted(pd.Timestamp(c))]
    Xt = {"close": X["close"].loc[:T], "member": X["member"].loc[:T], "sector": X["sector"],
          "pre_close": X["pre_close"], "earnings": X["earnings"][pd.to_datetime(X["earnings"]["date"]) <= T]}
    Wt = S.seasonal_weights(Xt)
    a = W.loc[T]; b = Wt.loc[T].reindex(a.index).fillna(0.0)
    d = (a - b).abs().max()
    out.append((T.date(), round(float(d), 10), int((a != 0).sum())))
    print(T.date(), "max |dw| = %.2e" % d, "names", (a != 0).sum(), flush=True)
pd.DataFrame(out, columns=["cut", "max_abs_diff", "names"]).to_csv(os.path.join(HERE, "lookahead_check_out.csv"), index=False)
