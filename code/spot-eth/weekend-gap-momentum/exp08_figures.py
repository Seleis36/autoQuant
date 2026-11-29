"""Figures for the report / alpha spec (static PNG, light surface, reference palette)."""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from common import REPO, IS_END, OOS_START

OUT = f"{REPO}/past_research/spot-eth/weekend-gap-momentum"
BLUE, ORANGE, GREY, TXT = "#257de0", "#f47230", "#9c9c9c", "#191919"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": GREY, "axes.labelcolor": TXT,
                     "xtick.color": TXT, "ytick.color": TXT, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "grid.color": "#e6e6e6",
                     "grid.linewidth": 0.6})

d = pd.read_parquet("exp07_daily_net.parquet")["net"]
eq = (1 + d).cumprod()
fig, ax = plt.subplots(figsize=(9, 3.6))
ax.plot(eq.index, eq.values, color=BLUE, lw=2)
ax.axvspan(pd.Timestamp(OOS_START), eq.index.max(), color=GREY, alpha=0.12, lw=0)
ax.text(pd.Timestamp(OOS_START) + pd.Timedelta(days=20), eq.max() * 0.97, "out of sample", color=TXT, va="top")
ax.set_title("weekend-gap-momentum: growth of 1 (hourly bars, 10 bp/side, 1x, ~8 trades/yr)", loc="left", color=TXT)
ax.set_ylabel("equity")
fig.tight_layout(); fig.savefig(f"{OUT}/equity.png", dpi=130); plt.close(fig)

ev = pd.read_csv("exp01_ETHUSDT_weekends.csv", index_col=0, parse_dates=True).dropna(subset=["Wz", "f6h"])
fig, ax = plt.subplots(figsize=(6.5, 4.2))
for lbl, m, c in (("IS 2017-23", ev.index <= IS_END, BLUE), ("OOS 2024-26", ev.index >= OOS_START, ORANGE)):
    ax.scatter(ev.loc[m, "Wz"], ev.loc[m, "f6h"] * 1e4, s=14, color=c, alpha=0.7, label=lbl, edgecolor="white", lw=0.5)
ax.axvline(1, color=GREY, lw=1, ls="--"); ax.axvline(-1, color=GREY, lw=1, ls="--")
ax.axhline(0, color=GREY, lw=1)
ax.set_xlabel("weekend move Wz (vol-scaled, Fri CME close -> Sun reopen)")
ax.set_ylabel("next-6h ETH return after the reopen (bp)")
ax.set_title("Weekend move vs the first 6 hours of the week", loc="left", color=TXT)
ax.legend(frameon=False)
fig.tight_layout(); fig.savefig(f"{OUT}/scatter_weekend_vs_6h.png", dpi=130); plt.close(fig)
print("ok")
