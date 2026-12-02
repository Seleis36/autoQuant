import os, sys
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(HERE, "..", "..", "..")
OUTS = [os.path.join(R, "past_research", "us-large-cap", "return-seasonality", "figures"),
        os.path.join(R, "alphas", "us-large-cap", "return-seasonality")]
for o in OUTS: os.makedirs(o, exist_ok=True)
n = pd.read_parquet(os.path.join(HERE, "nets_s3_comp_earn_lin.parquet")).iloc[:, 0]
ns = {k: pd.read_parquet(os.path.join(HERE, f"nets_s1_{k}_sector_linear.parquet")).iloc[:, 0] for k in ["smo_y6-20", "smo_y1-5"]}
A = pd.read_csv(os.path.join(HERE, "screen2_presample.csv"))
fig, ax = plt.subplots(1, 3, figsize=(16, 4.5))
(1 + n).cumprod().plot(ax=ax[0], label="earnings-month composite (spec)", color="#246")
for k, v in ns.items(): (1 + v).cumprod().plot(ax=ax[0], label=f"{k}, all names", alpha=0.7)
ax[0].axvline(pd.Timestamp("2018-01-01"), ls="--", color="gray"); ax[0].legend(fontsize=8); ax[0].set_title("Net equity, 5 bp/side, gross 1")
p = A.pivot(index="sig", columns="period", values="IC_t")
p.plot(kind="bar", ax=ax[1]); ax[1].axhline(0, color="k", lw=0.5); ax[1].set_title("Monthly IC t-stat by period (all names)")
yr = n.groupby(n.index.year).apply(lambda x: x.mean() / x.std() * np.sqrt(252))
ax[2].bar(yr.index, yr.values, color=["#48c" if y < 2018 else "#c84" for y in yr.index]); ax[2].axhline(0, color="k", lw=0.5)
ax[2].set_title("Yearly net Sharpe (spec)")
plt.tight_layout()
for o in OUTS: plt.savefig(os.path.join(o, "01_seasonality.png"), dpi=110)
print("ok")
