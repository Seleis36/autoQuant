"""Quantify the `Fundamentals.latest_avg` versioning quirk on the QVC sleeve (NOT a change to the
deployed code). The shipped reader keeps, per (ticker, tag priority, period end), the shortest-
duration row whatever its filing date, so a 3-month average first disclosed later (as a
comparative) makes the whole period unavailable until that later filing; a live run would use
the earlier-filed longer-duration average meanwhile. The versioned reader keeps every row that
shortens the duration among rows filed so far, so the value at t is the one a live run on t sees.
Prints QVC net Sharpe both ways and the truncation diff at 2016-04-29 under the patch."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); U = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(U, "shared")); sys.path.insert(0, os.path.join(U, "quality-value-composite"))
from modload import load
import xbrl
from xbrl import Fundamentals
from xs_lib import xs_backtest
from common import splits_row
qvc = load(os.path.join(U, "quality-value-composite", "strategy.py"))
rm = load(os.path.join(U, "residual-momentum", "strategy.py"))


def latest_avg_versioned(self, concepts, unit="shares"):
    f = self._dur_facts(concepts, unit)
    f = f[(f.dur >= 80) & (f.dur <= 380)].sort_values(["ticker", "prio", "end", "filed", "dur"])
    f = f.assign(cm=f.groupby(["ticker", "prio", "end"])["dur"].cummin())
    f = f[f.dur == f.cm].drop_duplicates(["ticker", "prio", "end", "dur"], keep="first")
    return self._merge_prio(f.rename(columns={"filed": "avail"})[["ticker", "prio", "end", "avail", "val"]])


X = rm._panel_inputs()
ret = X["close"].pct_change(fill_method=None).loc["2011-01-01":]
F0 = Fundamentals()
W0 = qvc.qvc_weights(X, F=F0)
n0, s0 = xs_backtest(W0, ret.reindex(columns=W0.columns), cost_bps=5.0)
Fundamentals.latest_avg = latest_avg_versioned
F1 = Fundamentals()
W1 = qvc.qvc_weights(X, F=F1)
n1, s1 = xs_backtest(W1, ret.reindex(columns=W1.columns), cost_bps=5.0)
print("QVC shipped  :", {k: round(v, 3) for k, v in splits_row(n0, s0).items()})
print("QVC versioned:", {k: round(v, 3) for k, v in splits_row(n1, s1).items()})
print("daily corr %.4f, mean |dW| per day %.5f, max %.4f" % (n0.corr(n1), (W0 - W1.reindex_like(W0).fillna(0)).abs().sum(axis=1).mean(),
      (W0 - W1.reindex_like(W0).fillna(0)).abs().max().max()))
d = pd.Timestamp("2016-04-29")
divF = F1.div_factor(X["close"])
sf = F1.split_factor_after(pd.DatetimeIndex([d]), list(X["close"].columns)).iloc[0]
Xt = {"close": X["close"].loc[:d] / divF.loc[d] * sf, "member": X["member"].loc[:d], "sector": X["sector"], "rsp": X["rsp"].loc[:d]}
Ft = Fundamentals(); Ft.facts = Ft.facts[Ft.facts.filed <= d]
act = Ft.actions[Ft.actions.date <= d].copy(); act["dividend"] = act.dividend * act.ticker.map(sf).fillna(1.0).values; Ft.actions = act
Wt = qvc.qvc_weights(Xt, F=Ft)
print("versioned truncation diff at 2016-04-29: %.2e" % (W1.loc[d] - Wt.loc[d].reindex(W1.columns).fillna(0)).abs().max())
