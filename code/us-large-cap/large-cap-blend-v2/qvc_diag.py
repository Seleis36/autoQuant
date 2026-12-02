"""Diagnose the QVC truncation diff at a cut date: which tickers / which signals differ."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); U = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(U, "shared")); sys.path.insert(0, os.path.join(U, "quality-value-composite"))
from modload import load
from xbrl import Fundamentals
qvc = load(os.path.join(U, "quality-value-composite", "strategy.py"))
rm = load(os.path.join(U, "residual-momentum", "strategy.py"))
import signals as SG
X = rm._panel_inputs()
d = pd.Timestamp(sys.argv[1] if len(sys.argv) > 1 else "2016-04-29")
F_full = Fundamentals()
divF = F_full.div_factor(X["close"])
sf = F_full.split_factor_after(pd.DatetimeIndex([d]), list(X["close"].columns)).iloc[0]
Xt = {"close": X["close"].loc[:d] / divF.loc[d] * sf, "member": X["member"].loc[:d], "sector": X["sector"], "rsp": X["rsp"].loc[:d]}
Ft = Fundamentals(); Ft.facts = Ft.facts[Ft.facts.filed <= d]
act = Ft.actions[Ft.actions.date <= d].copy(); act["dividend"] = act.dividend * act.ticker.map(sf).fillna(1.0).values; Ft.actions = act
S_full, aux_full = qvc.build_signals(X["close"], F_full)
S_t, aux_t = qvc.build_signals(Xt["close"], Ft)
rows = []
for k in S_full:
    a = S_full[k].loc[d]; b = S_t[k].loc[d].reindex(a.index)
    diff = (a - b).abs()
    bad = diff[(diff > 1e-9 * (1 + a.abs())) | (a.isna() != b.isna())]
    if len(bad):
        rows.append((k, len(bad), list(bad.sort_values(ascending=False).index[:8])))
for k in aux_full:
    try:
        a = aux_full[k].loc[d]; b = aux_t[k].loc[d].reindex(a.index)
        diff = ((a - b).abs() / a.abs().clip(lower=1e-12))
        bad = diff[(diff > 1e-6) | (a.isna() != b.isna())]
        if len(bad): rows.append(("aux:" + k, len(bad), list(bad.sort_values(ascending=False).index[:8])))
    except Exception as e:
        pass
for r in rows: print(r)
