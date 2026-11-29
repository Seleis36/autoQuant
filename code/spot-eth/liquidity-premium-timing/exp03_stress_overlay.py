"""The one rule that added to the TF in exp02 is R4: hold max(TF, inverse-vol x 1{ILQ > theta}) --
buy ETH on illiquidity spikes whatever the trend. Checks:
  * neighbourhood: theta {0.5, 1, 1.5, 2} x signal {ILQ, ILQ 3d mean} x size {inverse-vol, 0.5 x inv-vol}
  * placebos with the SAME rule on: RV z365 (is it just high-vol days?), |1d return| z365 (just big moves?),
    each single liquidity measure (is the composite needed?)
  * ILQ residualised on log RV (5m) z365: the part of illiquidity not explained by volatility
  * stationary block bootstrap of the Sharpe lift vs TF (block 20 d)
"""
import numpy as np
import pandas as pd
from exp01_screen import SPL, START, ek, load_liq, zs

close = ek.daily()["Close"]
L = load_liq().reindex(close.index)
comps = {"amihud": zs(np.log(L["amihud"]), 365), "kyle": zs(np.log(L["kyle"].clip(lower=1e-6)), 365),
         "cs": zs(np.log(L["cs_spread"]), 365)}
ilq = pd.concat(comps, axis=1).mean(axis=1)
rvz = zs(np.log(L["rv5"]), 365)
absr = zs(np.log(close).diff().abs(), 365)
# residual of ILQ on RV z (rolling 365d OLS, past data only)
cov = ilq.rolling(365, min_periods=180).cov(rvz)
var = rvz.rolling(365, min_periods=180).var()
b = cov / var
ilq_res = ilq - b * rvz
vs = ek.vol_scalar(close, target=0.40)
tf = ek.baselines(close)["TF_live"]
splits = {"Full": (START, None), **SPL}
base = ek.stats_row(tf.loc[START:], close, 10.0, START, None, splits)


def r4(sig, th, size=1.0):
    return np.maximum(tf, size * vs * (sig.fillna(-9) > th)).loc[START:]


rows = {}
for nm, sig in {"ILQ": ilq, "ILQ_m3": ilq.rolling(3).mean(), "ILQ_resid_RV": ilq_res, "placebo RVz": rvz,
                "placebo |r|z": absr, "amihud": comps["amihud"], "kyle": comps["kyle"], "cs": comps["cs"]}.items():
    for th in (0.5, 1.0, 1.5, 2.0):
        for size in (1.0, 0.5):
            if size == 0.5 and nm not in ("ILQ", "ILQ_m3"):
                continue
            s = ek.stats_row(r4(sig, th, size), close, 10.0, START, None, splits)
            rows[(nm, th, size)] = {"Full": s["Sh_Full"], "IS": s["Sh_IS"], "OOS": s["Sh_OOS"],
                                    "dIS": s["Sh_IS"] - base["Sh_IS"], "dOOS": s["Sh_OOS"] - base["Sh_OOS"],
                                    "MDD": s["MDD"], "Expo": s["Expo"], "Turn": s["Turn"]}
r = pd.DataFrame(rows).T
r.index.names = ["signal", "theta", "size"]
pd.set_option("display.width", 200)
print(f"TF baseline: Full {base['Sh_Full']:.2f} IS {base['Sh_IS']:.2f} OOS {base['Sh_OOS']:.2f}")
print(r.round(2).to_string())
print("\nshare of cells with lift > 0 in BOTH halves, by signal:")
print(((r["dIS"] > 0) & (r["dOOS"] > 0)).groupby(level=0).mean().round(2).to_string())
print("median lift IS / OOS by signal:")
print(r.groupby(level=0)[["dIS", "dOOS"]].median().round(3).to_string())

# bootstrap the lift of the a-priori cell (ILQ, theta 1, size 1) vs TF
net_a = ek.bt(r4(ilq, 1.0), close)[0].loc[START:]
net_b = ek.bt(tf.loc[START:], close)[0].loc[START:]
D = pd.concat([net_a, net_b], axis=1).dropna().to_numpy()
rng = np.random.default_rng(1)
n, B, blk = len(D), 2000, 20
lifts = []
for _ in range(B):
    idx = []
    while len(idx) < n:
        s0 = rng.integers(0, n)
        idx.extend(range(s0, min(s0 + rng.geometric(1 / blk), n)))
    x = D[np.array(idx[:n])]
    sh = x.mean(0) / x.std(0) * np.sqrt(365)
    lifts.append(sh[0] - sh[1])
lifts = np.array(lifts)
print(f"\nbootstrap lift (ILQ>1 OR-rule vs TF): mean {lifts.mean():+.3f}, 90% CI [{np.quantile(lifts, .05):+.3f}, {np.quantile(lifts, .95):+.3f}], P(lift>0) {np.mean(lifts > 0):.2f}")
r.to_csv("exp03_stress_overlay.csv")
