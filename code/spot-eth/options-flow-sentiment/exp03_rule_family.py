"""Three a-priori ways to trade the retail option-flow z (contrarian), each evaluated over the whole
18-cell family (bucket in {10-50k, 50-250k, <250k} x smoothing {7, 14} x z window {90, 180, 365}),
reporting the family median rather than a picked cell:

  veto   : live trend filter, flat while z > +1 (retail heavily net-long delta)
  tilt   : live trend filter x clip(1 - z/2, 0, 1)       (z = 0 -> TF, z >= 2 -> flat)
  ls     : sim-book timer, weight = -clip(z, -1, 1) x inverse-vol (40 %, cap 1)
  ls_tf  : TF + 0.5 x ls (a blend, max |w| 1.5 -> capped at 1)
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "code", "spot-eth", "shared"))
import evalkit as ek  # noqa: E402
from exp01_ic_screen import START, load_features  # noqa: E402
from exp02_retail_flow import zfeat  # noqa: E402

f = load_features()
f["dflow_lt250k"] = f["dflow_small"]
close_all = ek.daily()["Close"]
vs = ek.vol_scalar(close_all, target=0.40)
tfw = ek.baselines(close_all)["TF_live"]
splits = {"Full": (START, None), "IS": (START, "2023-12-31"), "OOS": ("2024-01-01", None)}
cells = [(b, m, zw) for b in ("dflow_10_50k", "dflow_50_250k", "dflow_lt250k") for m in (7, 14) for zw in (90, 180, 365)]

res = {}
for b, m, zw in cells:
    z = zfeat(f[b].astype(float), m, zw).reindex(close_all.index)
    zf = z.fillna(0.0)
    ws = {
        "veto": tfw * (zf <= 1).astype(float),
        "tilt": tfw * np.clip(1 - zf / 2, 0, 1),
        "ls": -np.clip(zf, -1, 1) * vs,
        "ls_tf": np.clip(tfw - 0.5 * np.clip(zf, -1, 1) * vs, -1, 1),
    }
    for k, w in ws.items():
        res[(k, b, m, zw)] = ek.stats_row(w.loc[START:], close_all, 10.0, START, None, splits,
                                          bench=ek.bt(tfw, close_all)[0].loc[START:])
r = pd.DataFrame(res).T
r.index.names = ["rule", "bucket", "m", "zw"]
base = ek.stats_row(tfw.loc[START:], close_all, 10.0, START, None, splits)
print("live TF on the same sample: Full %.2f IS %.2f OOS %.2f MDD %.1f%%" % (base["Sh_Full"], base["Sh_IS"], base["Sh_OOS"], base["MDD"] * 100))
cols = ["Sh_Full", "Sh_IS", "Sh_OOS", "MDD", "Turn", "rho_Full", "a_t_IS", "a_t_OOS"]
pd.set_option("display.width", 220)
print("\n=== family medians (18 cells) ===")
print(r.groupby("rule")[cols].median().round(2).to_string())
print("\n=== share of cells beating TF (Sharpe) IS / OOS / both ===")
for rule in ("veto", "tilt", "ls_tf"):
    x = r.loc[rule]
    print(rule, round((x["Sh_IS"] > base["Sh_IS"]).mean(), 2), round((x["Sh_OOS"] > base["Sh_OOS"]).mean(), 2),
          round(((x["Sh_IS"] > base["Sh_IS"]) & (x["Sh_OOS"] > base["Sh_OOS"])).mean(), 2))
print("\nls cells:")
print(r.loc["ls"][cols].round(2).to_string())
r.to_csv(os.path.join(HERE, "exp03_rule_family.csv"))
