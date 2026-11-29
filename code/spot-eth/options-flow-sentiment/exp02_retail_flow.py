"""Re-framing of the screen's one consistent feature: retail-sized option delta flow, contrarian.

exp01 candidate: dflow_small_z180 (non-block trades < $250k notional; net delta bought by takers
/ |delta| traded; 7d mean z-scored on 180d) -> partial IC -0.13 at 14d IS (t -2.6), -0.14 OOS
(t -1.9). Here:
  1. neighbourhood: size bucket (<10k, 10-50k, 50-250k, <250k) x smoothing (3, 7, 14d) x
     z window (90, 180, 365d) at h = 7 / 14 -- does the sign hold everywhere or only in one cell?
  2. the perp-crowding-style rule, a priori: hold ETH x inverse-vol (40 %, cap 1) while the
     retail flow z is below 0 (retail not net-long delta), daily at 00:00 UTC, 10 bp/side;
     same for the whole neighbourhood; additivity on the live trend filter (gate and alpha).
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "code", "spot-eth", "shared"))
import evalkit as ek  # noqa: E402
from exp01_ic_screen import START, SPL, load_features  # noqa: E402

f = load_features()
d = ek.daily()
close_all = d["Close"]
close = close_all.loc[START:]
ctrl = ek.trend_controls(close_all).loc[START:]
f["dflow_lt250k"] = f["dflow_small"]
BUCKETS = ["dflow_lt10k", "dflow_10_50k", "dflow_50_250k", "dflow_lt250k", "dflow_big", "dflow_blk"]


def zfeat(s, m, zw):
    sm = s.rolling(m, min_periods=max(2, m - 2)).mean()
    return (sm - sm.rolling(zw, min_periods=zw // 2).mean()) / sm.rolling(zw, min_periods=zw // 2).std()


rows = []
sig = {}
for b in BUCKETS:
    for m in (3, 7, 14):
        for zw in (90, 180, 365):
            z = zfeat(f[b].astype(float), m, zw).reindex(close.index)
            sig[(b, m, zw)] = z
            r = {"bucket": b, "m": m, "zw": zw}
            for h in (7, 14):
                for k, (a, e) in SPL.items():
                    o = ek.ic(z, close, h, a, e, ctrl)
                    r[f"h{h}_{k}_t"] = o["t"]
            rows.append(r)
nb = pd.DataFrame(rows)
pd.set_option("display.width", 220)
print("=== partial-IC t, neighbourhood ===")
print(nb.round(1).to_string(index=False))
print("\nshare of cells with negative partial t (h14): IS",
      (nb.groupby("bucket")["h14_IS_t"].apply(lambda x: (x < 0).mean())).round(2).to_dict())
print("OOS", (nb.groupby("bucket")["h14_OOS_t"].apply(lambda x: (x < 0).mean())).round(2).to_dict())

# trading rule: long x vol while z < 0 (contrarian)
vs = ek.vol_scalar(close_all, target=0.40)
tfw = ek.baselines(close_all)["TF_live"]
splits = {"Full": (START, None), "IS": (START, "2023-12-31"), "OOS": ("2024-01-01", None)}
ws = {"volBH": vs.loc[START:], "TF_live": tfw.loc[START:]}
for key, z in sig.items():
    if key[0] in ("dflow_lt10k", "dflow_10_50k", "dflow_lt250k") and key[2] == 180:
        g = (z < 0).astype(float)
        ws[f"{key[0]}_m{key[1]}"] = (g * vs).loc[START:]
        ws[f"TF&{key[0]}_m{key[1]}"] = (g * tfw).loc[START:]
tab = ek.table(ws, close_all, cost_bps=10.0, start=START, splits=splits, bench_w=tfw)
cols = ["Sh_Full", "Sh_IS", "Sh_OOS", "CAGR", "MDD", "Turn", "Expo", "rho_Full", "a_t_IS", "a_t_OOS"]
print("\n=== rules (10 bp/side; rho / alpha t vs live TF) ===")
print(ek.show(tab[cols]))
tab.to_csv(os.path.join(HERE, "exp02_rules.csv"))
nb.to_csv(os.path.join(HERE, "exp02_neighbourhood.csv"), index=False)
