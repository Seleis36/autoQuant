"""Re-framing: exp01 shows F&G carries a MOMENTUM sign (greed -> higher returns, partial IC t +2.1-2.7
IS), not the contrarian one. Family of momentum-reading rules, reported in full:
standalone long x inverse-vol while F&G > x (x = 40/50/60) or z365 > 0, and the same as an AND gate
on the live trend filter."""
import numpy as np
import pandas as pd
from exp01_screen import START, SPL, ek, load_fng

close = ek.daily()["Close"]
f = load_fng(close.index, 1)
fz = f.fillna(50)
z365 = ((f - f.rolling(365, min_periods=180).mean()) / f.rolling(365, min_periods=180).std()).fillna(0)
vs = ek.vol_scalar(close, target=0.40)
tf = ek.baselines(close)["TF_live"]
ws = {"TF_live": tf, "volBH": vs}
for x in (40, 50, 60):
    ws[f"long F&G>{x}"] = vs * (fz > x)
    ws[f"TF & F&G>{x}"] = tf * (fz > x)
ws["long z365>0"] = vs * (z365 > 0)
ws["TF & z365>0"] = tf * (z365 > 0)
ws["TF | F&G>60 (OR)"] = np.maximum(tf, vs * (fz > 60))
ws = {k: v.loc[START:] for k, v in ws.items()}
tab = ek.table(ws, close, 10.0, START, None, {"Full": (START, None), **SPL}, bench_w=tf)
print(ek.show(tab[["Sh_Full", "Sh_IS", "Sh_OOS", "CAGR", "MDD", "Turn", "Expo", "rho_Full", "a_t_IS", "a_t_OOS"]]))
tab.to_csv("exp02_momentum_rules.csv")
