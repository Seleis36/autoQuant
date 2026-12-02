import os, sys
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "..", "past_research", "us-large-cap", "analyst-revision-drift", "figures")
os.makedirs(OUT, exist_ok=True)
ev = pd.read_csv(os.path.join(HERE, "event_profile_results.csv")).set_index("cat")
cols = ["(-21,-1]", "(-1,0]", "(0,1]", "(0,5]", "(0,21]", "(0,63]"]
fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
ev.loc[["up", "down", "init_buy", "pt_raise_big", "pt_lower_big"], cols].T.plot(kind="bar", ax=ax[0])
ax[0].set_title("Sector-residual return around analyst actions (bp)\nentry at close of day 0"); ax[0].axhline(0, color="k", lw=0.5)
r = pd.read_csv(os.path.join(HERE, "screen1_results.csv")).set_index("sig").sort_values("IC_t")
ax[1].barh(r.index, r["IC_t"], color=["#c44" if v < 0 else "#48c" for v in r["IC_t"]])
ax[1].axvline(2, ls="--", color="gray"); ax[1].axvline(-2, ls="--", color="gray")
ax[1].set_title("Monthly rank-IC t-stat, 2012-07..2026 (sector-neutral)")
plt.tight_layout(); plt.savefig(os.path.join(OUT, "01_event_profile_ic.png"), dpi=110)
print("ok")
