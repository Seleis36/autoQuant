import os, sys
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(HERE, "..", "..", "..")
OUTS = [os.path.join(R, "past_research", "us-large-cap", "large-cap-blend-v2", "figures"), os.path.join(R, "alphas", "us-large-cap", "large-cap-blend-v2")]
for o in OUTS: os.makedirs(o, exist_ok=True)
v2 = pd.read_parquet(os.path.join(HERE, "nets_v2_v2.parquet")).iloc[:, 0]
v1 = pd.read_parquet(os.path.join(HERE, "nets_v2_v1.parquet")).iloc[:, 0]
S = pd.read_parquet(os.path.join(HERE, "nets_v2_sleeves.parquet"))
fig, ax = plt.subplots(1, 3, figsize=(17, 4.6))
(1 + v2).cumprod().plot(ax=ax[0], label="v2: five sleeves", color="#246"); (1 + v1).cumprod().plot(ax=ax[0], label="v1: deployed four", color="#c84")
ax[0].set_yscale("log"); ax[0].axvline(pd.Timestamp("2018-01-01"), ls="--", color="gray"); ax[0].legend(); ax[0].set_title("Net equity, 5 bp/side (log)")
sh = lambda x: x.mean() / x.std() * np.sqrt(252)
y = pd.DataFrame({"v1": v1.groupby(v1.index.year).apply(sh), "v2": v2.groupby(v2.index.year).apply(sh)})
y.plot(kind="bar", ax=ax[1], color=["#c84", "#246"]); ax[1].axhline(0, color="k", lw=0.5); ax[1].set_title("Yearly net Sharpe")
C = S.corr()
im = ax[2].imshow(C.values, cmap="RdBu_r", vmin=-1, vmax=1); ax[2].set_xticks(range(len(C))); ax[2].set_xticklabels(C.columns); ax[2].set_yticks(range(len(C))); ax[2].set_yticklabels(C.columns)
for i in range(len(C)):
    for j in range(len(C)): ax[2].text(j, i, f"{C.values[i, j]:.2f}", ha="center", va="center", fontsize=8)
ax[2].set_title("Sleeve daily correlation 2011-2026")
plt.tight_layout()
for o in OUTS: plt.savefig(os.path.join(o, "01_blend_v2.png"), dpi=110)
print("ok")
