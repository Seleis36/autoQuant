"""vectorbt cross-check of the research engine + breadth diagnostic (thin vs thick months)."""
import os, sys
import numpy as np, pandas as pd
import vectorbt as vbt
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "shared"))
from modload import load
from xs_lib import xs_backtest
S = load(os.path.join(HERE, "strategy.py"))
X = S.panel_inputs()
W = S.seasonal_weights(X)
close = X["close"].loc[W.index[0]:]
ret = close.pct_change(fill_method=None)
net, st = xs_backtest(W, ret, cost_bps=5.0)
cols = W.columns[(W != 0).any()]
px = close[cols].ffill().bfill()
w = W[cols]
chg = w.ne(w.shift()).any(axis=1)
size = w.where(chg, np.nan)              # order only on rebalance days
pf = vbt.Portfolio.from_orders(px, size=size, size_type="targetpercent", fees=0.0005, cash_sharing=True,
                               group_by=True, call_seq="auto", freq="1D", init_cash=1e6)
r = pf.returns()
sh = lambda x: x.mean() / x.std() * np.sqrt(252)
print("research engine: full %.3f IS %.3f OOS %.3f" % (sh(net), sh(net.loc[:"2017"]), sh(net.loc["2018":])))
print("vectorbt:        full %.3f IS %.3f OOS %.3f  corr %.3f" % (sh(r), sh(r.loc[:"2017"]), sh(r.loc["2018":]), np.corrcoef(r.reindex(net.index).fillna(0), net)[0, 1]))
names = (W != 0).sum(axis=1)
thick = names >= 100
print("share of days thick:", round(thick.mean(), 2))
for lab, sel in [("thick(>=100 names)", thick), ("thin(<100)", ~thick)]:
    x = net[sel.reindex(net.index).fillna(False)]
    print(lab, "Sharpe full %.2f IS %.2f OOS %.2f  ann.ret %.2f%%" % (sh(x), sh(x.loc[:"2017"]), sh(x.loc["2018":]), x.mean() * 252 * 100))
