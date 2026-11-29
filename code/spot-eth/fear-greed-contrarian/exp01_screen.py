"""Fear & Greed as an ETH timer: IC screen (raw and partial on trend controls) and a-priori rules.

Alignment: the value stamped D is shifted to bar D (i.e. used at D+1 00:00, one day later than it
is published) -- `lag=1`. `lag=0` (use it at D 00:00, i.e. on bar D-1) is reported as a check.

Features: level, 7d change, level z vs 90d / 365d, extreme-fear (<= 20) and extreme-greed (>= 80)
indicators, days spent in extreme fear over the last 30d.
Rules (all a priori, contrarian "be greedy when others are fearful"):
  R1 fear-buy      : long x inverse-vol while F&G <= 25
  R2 greed-veto    : live TF, flat while F&G >= 80
  R3 TF+fear       : max(TF, inverse-vol x 1{F&G <= 20})  -- buy capitulation even in downtrends
  R4 tilt          : live TF x clip((100 - F&G)/50, 0, 1)  -- scale down as greed rises above 50
  R5 TF x not-fear : live TF, flat while F&G <= 25  (the momentum reading, for the sign check)
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "code", "spot-eth", "shared"))
import evalkit as ek  # noqa: E402

START = "2018-02-15"
SPL = {"IS": (START, "2023-12-31"), "OOS": ("2024-01-01", None)}


def load_fng(close_index, lag=1):
    s = pd.read_parquet(os.path.join(REPO, "data", "FEARGREED_d.parquet"))["fng"]
    s = s.reindex(pd.date_range(s.index.min(), s.index.max(), freq="D")).ffill(limit=3)
    s.index = s.index - pd.Timedelta(days=1 - lag)   # lag=1: stamp D -> bar D; lag=0: stamp D -> bar D-1
    return s.reindex(close_index)


def features(f):
    z = lambda w: (f - f.rolling(w, min_periods=w // 2).mean()) / f.rolling(w, min_periods=w // 2).std()
    return {"level": f, "chg7": f - f.shift(7), "z90": z(90), "z365": z(365),
            "xfear": (f <= 20).astype(float).where(f.notna()), "xgreed": (f >= 80).astype(float).where(f.notna()),
            "fear_days30": (f <= 20).astype(float).rolling(30, min_periods=20).sum()}


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    close = ek.daily()["Close"]
    ctrl = ek.trend_controls(close)
    for lag in (1, 0):
        f = load_fng(close.index, lag)
        feats = {k: v.loc[START:] for k, v in features(f).items()}
        H = (1, 3, 7, 14, 30)
        raw = ek.ic_table(feats, close.loc[START:], horizons=H, splits=SPL)
        par = ek.ic_table(feats, close.loc[START:], horizons=H, controls=ctrl.loc[START:], splits=SPL)
        cols = [c for c in raw.columns if c.endswith("_t")]
        print(f"\n=== lag={lag}: RAW IC t (IS/OOS) ===")
        print(raw[cols].round(1).to_string())
        print(f"=== lag={lag}: PARTIAL IC t (IS/OOS) ===")
        print(par[cols].round(1).to_string())
        print(f"=== lag={lag}: raw IC value h30 IS/OOS ===")
        print(raw[["h30_IS", "h30_OOS"]].round(3).to_string())
        if lag == 0:
            break
        vs = ek.vol_scalar(close, target=0.40)
        tf = ek.baselines(close)["TF_live"]
        fz = f.fillna(50)
        ws = {
            "volBH": vs, "TF_live": tf,
            "R1 fear-buy": vs * (fz <= 25),
            "R2 greed-veto": tf * (fz < 80),
            "R3 TF+fear": np.maximum(tf, vs * (fz <= 20)),
            "R4 tilt": tf * np.clip((100 - fz) / 50, 0, 1),
            "R5 TF x not-fear": tf * (fz > 25),
        }
        ws = {k: v.loc[START:] for k, v in ws.items()}
        splits = {"Full": (START, None), **SPL}
        tab = ek.table(ws, close, 10.0, START, None, splits, bench_w=tf)
        print("\n=== rules, 10 bp/side (rho / alpha t vs live TF) ===")
        print(ek.show(tab[["Sh_Full", "Sh_IS", "Sh_OOS", "CAGR", "MDD", "Turn", "Expo", "rho_Full", "a_t_IS", "a_t_OOS"]]))
        tab.to_csv(os.path.join(HERE, "exp01_rules.csv"))
        par.to_csv(os.path.join(HERE, "exp01_ic_partial.csv"))
