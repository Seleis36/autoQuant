"""IC screen: ETH spot illiquidity (level relative to its own history) vs forward ETH returns.

Illiquidity falls ~100x over the sample as volume grows, so every measure enters as a z-score of
its log against its own trailing 90 / 365 days (raw and 7d-smoothed). Partial ICs control for
evalkit.trend_controls (1-60d returns, SMA40 state, RV20) plus log RV from 5m bars -- illiquidity
and volatility move together, and the question is what illiquidity says beyond volatility.
Amihud (2002) / Bianchi-Babiak-Dickerson (2022) predict a POSITIVE sign (illiquid -> higher
expected return). Sample 2017-11 ->, IS <= 2023 / OOS 2024+.
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "code", "spot-eth", "shared"))
import evalkit as ek  # noqa: E402

START = "2018-01-01"
SPL = {"IS": (START, "2023-12-31"), "OOS": ("2024-01-01", None)}


def load_liq():
    L = pd.read_parquet(os.path.join(REPO, "data", "ETHUSDT_liquidity_d.parquet"))
    L.index = pd.DatetimeIndex(L.index)
    return L


def zs(x, w):
    return (x - x.rolling(w, min_periods=w // 2).mean()) / x.rolling(w, min_periods=w // 2).std()


def features(L):
    base = {"amihud": np.log(L["amihud"]), "amihud_d": np.log(L["amihud_d"].clip(lower=1e-6)),
            "kyle": np.log(L["kyle"].clip(lower=1e-6)), "kyle_r2": L["kyle_r2"], "cs_spread": np.log(L["cs_spread"]),
            "qv": np.log(L["qv"]), "avg_trade": np.log(L["avg_trade"]), "flow_imb": L["flow_imb"]}
    out = {}
    for k, v in base.items():
        out[f"{k}_z90"] = zs(v, 90)
        out[f"{k}_z365"] = zs(v, 365)
        out[f"{k}_m7z365"] = zs(v.rolling(7, min_periods=5).mean(), 365)
    return out


if __name__ == "__main__":
    pd.set_option("display.width", 230)
    close = ek.daily()["Close"]
    L = load_liq().reindex(close.index)
    ctrl = ek.trend_controls(close)
    ctrl["lrv5"] = np.log(L["rv5"]).rolling(7, min_periods=5).mean()
    ctrl["lrv1"] = np.log(L["rv5"])
    feats = {k: v.loc[START:] for k, v in features(L).items()}
    H = (1, 3, 7, 14, 30)
    raw = ek.ic_table(feats, close.loc[START:], horizons=H, splits=SPL)
    par = ek.ic_table(feats, close.loc[START:], horizons=H, controls=ctrl.loc[START:], splits=SPL)
    cols = [c for c in raw.columns if c.endswith("_t")]
    print("=== RAW IC t (IS / OOS) ===")
    print(raw[cols].round(1).to_string())
    print("\n=== PARTIAL IC t (trend controls + log RV) ===")
    print(par[cols].round(1).to_string())
    for h in H:
        print(f"h{h}: rank corr partial t IS vs OOS {par[f'h{h}_IS_t'].corr(par[f'h{h}_OOS_t'], method='spearman'):+.2f}")
    raw.to_csv(os.path.join(HERE, "exp01_ic_raw.csv"))
    par.to_csv(os.path.join(HERE, "exp01_ic_partial.csv"))
