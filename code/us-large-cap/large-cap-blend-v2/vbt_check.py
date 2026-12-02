"""vectorbt cross-check of the v2 blend at weights/3 (vectorbt cash accounts cannot borrow, so a
levered book under-holds at full scale; Sharpe is scale-invariant). Also writes the blend's
daily net returns and the figure inputs."""
import os, sys
import numpy as np, pandas as pd
import vectorbt as vbt
HERE = os.path.dirname(os.path.abspath(__file__)); U = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(U, "shared"))
from modload import load
from xs_lib import xs_backtest
B2 = load(os.path.join(HERE, "strategy.py"))
X = B2.panel_inputs()
W = B2.blend_weights(X)
close = X["close"].reindex(columns=W.columns).loc[W.index[0]:]
ret = close.pct_change(fill_method=None)
sh = lambda x: x.mean() / x.std() * np.sqrt(252)
net, st = xs_backtest(W / 3, ret, cost_bps=5.0)
cols = W.columns[(W != 0).any()]
px = close[cols].ffill().bfill()
w = (W[cols] / 3)
chg = w.ne(w.shift()).any(axis=1)
pf = vbt.Portfolio.from_orders(px, size=w.where(chg, np.nan), size_type="targetpercent", fees=0.0005, cash_sharing=True,
                               group_by=True, call_seq="auto", freq="1D", init_cash=1e7)
r = pf.returns()
print("research engine W/3: full %.3f IS %.3f OOS %.3f" % (sh(net), sh(net.loc[:"2017"]), sh(net.loc["2018":])))
print("vectorbt        W/3: full %.3f IS %.3f OOS %.3f  daily corr %.3f" % (sh(r), sh(r.loc[:"2017"]), sh(r.loc["2018":]),
      np.corrcoef(r.reindex(net.index).fillna(0), net)[0, 1]))
