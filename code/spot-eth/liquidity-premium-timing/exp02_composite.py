"""A-priori composite illiquidity index = mean of the three canonical measures, each as a z-score
of its log vs its own trailing 365 days: Amihud (5m median |r|/$vol), Kyle lambda (5m r on signed
taker $flow), Corwin-Schultz spread (1h high/low). Fixed before looking at rules: z365, equal
weights, no smoothing beyond what the rule states.
IC (raw / partial on trend + log RV), then rules at 10 bp/side:
  R1 long x inverse-vol while ILQ > 0                         (standalone premium harvest)
  R2 long x inverse-vol while ILQ(3d mean) > 0                (lower turnover)
  R3 TF x clip(1 + 0.5 ILQ, 0, 1)                             (tilt the trend filter)
  R4 max(TF, inverse-vol x 1{ILQ > 1})                        (provide liquidity in stress, any trend)
  R5 TF AND ILQ(3d) > -0.5                                     (veto very liquid / crowded days)
"""
import numpy as np
import pandas as pd
from exp01_screen import SPL, START, ek, load_liq, zs

close = ek.daily()["Close"]
L = load_liq().reindex(close.index)
ilq = pd.concat([zs(np.log(L["amihud"]), 365), zs(np.log(L["kyle"].clip(lower=1e-6)), 365),
                 zs(np.log(L["cs_spread"]), 365)], axis=1).mean(axis=1)
ctrl = ek.trend_controls(close)
ctrl["lrv5"] = np.log(L["rv5"]).rolling(7, min_periods=5).mean()
ctrl["lrv1"] = np.log(L["rv5"])
feats = {"ILQ": ilq.loc[START:], "ILQ_m3": ilq.rolling(3).mean().loc[START:]}
H = (1, 2, 3, 7, 14)
for nm, c in (("raw", None), ("partial", ctrl.loc[START:])):
    t = ek.ic_table(feats, close.loc[START:], horizons=H, controls=c, splits=SPL)
    print(f"--- {nm} IC / t ---")
    print(t.round(3).to_string())
# yearly IC h1 partial
rows = []
for y in range(2018, 2027):
    o = ek.ic(ilq, close, 1, f"{y}-01-01", f"{y}-12-31", ctrl)
    rows.append({"year": y, "ic": o["ic"], "t": o["t"]})
print(pd.DataFrame(rows).round(3).T.to_string())
vs = ek.vol_scalar(close, target=0.40)
tf = ek.baselines(close)["TF_live"]
i0 = ilq.fillna(0)
i3 = ilq.rolling(3).mean().fillna(0)
ws = {"TF_live": tf, "volBH": vs,
      "R1 vol x ILQ>0": vs * (i0 > 0), "R2 vol x ILQ3>0": vs * (i3 > 0),
      "R3 TF tilt": tf * np.clip(1 + 0.5 * i0, 0, 1), "R4 TF OR stress": np.maximum(tf, vs * (i0 > 1)),
      "R5 TF & ILQ3>-0.5": tf * (i3 > -0.5)}
ws = {k: v.loc[START:] for k, v in ws.items()}
tab = ek.table(ws, close, 10.0, START, None, {"Full": (START, None), **SPL}, bench_w=tf)
print(ek.show(tab[["Sh_Full", "Sh_IS", "Sh_OOS", "CAGR", "MDD", "Turn", "Expo", "rho_Full", "a_t_IS", "a_t_OOS"]]))
tab0 = ek.table(ws, close, 0.0, START, None, {"Full": (START, None), **SPL})
print("gross (0 bp):"); print(ek.show(tab0[["Sh_Full", "Sh_IS", "Sh_OOS"]]))
tab.to_csv("exp02_rules.csv")
