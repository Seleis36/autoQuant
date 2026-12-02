"""Truncation test for v2: every input cut at date d (prices re-based to d, fundamentals /
filing text / index changes / earnings dates cut at d), weights on d compared with the
full-sample weights, per sleeve and for the blend. Same procedure as large-cap-sleeve-blend."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); U = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(U, "shared"))
from modload import load
from xbrl import Fundamentals
B2 = load(os.path.join(HERE, "strategy.py"))
B = B2._v1
X = B2.panel_inputs()
F_full = Fundamentals()
divF = F_full.div_factor(X["close"])
S_txt = pd.read_parquet(B._txt.SIM)
CH = B._rec.load_changes()
full, parts = B2.blend_weights(X, return_sleeves=True)
rows = []
for d in sys.argv[1:] or ["2016-04-29", "2021-11-10", "2026-08-31"]:
    d = X["close"].index[X["close"].index.get_indexer([pd.Timestamp(d)], method="ffill")[0]]
    sf = F_full.split_factor_after(pd.DatetimeIndex([d]), list(X["close"].columns)).iloc[0]
    Xt = {"close": X["close"].loc[:d] / divF.loc[d] * sf, "member": X["member"].loc[:d], "sector": X["sector"],
          "rsp": X["rsp"].loc[:d], "pre_close": X["pre_close"],
          "earnings": X["earnings"][pd.to_datetime(X["earnings"]["date"]) <= d]}
    Ft = Fundamentals(); Ft.facts = Ft.facts[Ft.facts.filed <= d]
    act = Ft.actions[Ft.actions.date <= d].copy()
    act["dividend"] = act.dividend * act.ticker.map(sf).fillna(1.0).values
    Ft.actions = act
    Wt = {"RM": B._rm.residual_momentum_weights(Xt).loc["2011-01-01":],
          "QVC": B._qvc.qvc_weights(Xt, F=Ft),
          "TXT": B._txt.text_weights(Xt, sim=S_txt[S_txt.filing_date <= d]),
          "REC": B._rec.recon_weights(Xt, changes=CH[CH.eff <= d + pd.Timedelta(days=10)]),
          "SEAS": B2._seas.seasonal_weights(Xt)}
    bl = sum(Wt[k].loc[d].reindex(full.columns).fillna(0.0) * v for k, v in B2.MULT.items())
    for k in Wt:
        a = parts[k].loc[d].reindex(Wt[k].columns).fillna(0.0); b = Wt[k].loc[d]
        rows.append({"date": d.date(), "sleeve": k, "max_abs_dw": float((a - b).abs().max()), "gross": float(b.abs().sum())})
    rows.append({"date": d.date(), "sleeve": "BLEND", "max_abs_dw": float((full.loc[d] - bl).abs().max()), "gross": float(bl.abs().sum())})
    print(pd.DataFrame(rows[-6:]).to_string(index=False), flush=True)
out = pd.DataFrame(rows)
out.to_csv(os.path.join(HERE, "lookahead_check_out.csv"), index=False)
