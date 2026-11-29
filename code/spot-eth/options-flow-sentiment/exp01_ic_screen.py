"""IC screen of Deribit ETH option-flow / trade-IV features against ETH forward returns.

Features (data/DERIBIT_ETH_OPTFLOW_d.parquet, row D built from trades in UTC day D, observable at
D+1 00:00 = close of Binance daily bar D) in three transforms: raw daily value, 7-day mean, and
the 7-day mean z-scored against its own trailing 180 days. Horizons 1/3/7/14 days. Spearman IC
with HAC t, raw and partial (evalkit.trend_controls: past 1-60d returns, SMA40 state, RV20).
Sample 2019-04-01 -> ; IS <= 2023 / OOS 2024+ (the asset class's standing split).

Pre-registered selection rule (written before the screen was run): a feature is a candidate
only if its PARTIAL IC has |t| >= 2 IS at some horizon; its sign is fixed from IS and it is then
read OOS at the same horizon. Everything else is reported but not traded.
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "code", "spot-eth", "shared"))
import evalkit as ek  # noqa: E402

START = "2019-04-01"
SPL = {"IS": (START, "2023-12-31"), "OOS": ("2024-01-01", None)}
BASE = ["pcr_vol", "pcr_buy", "net_call", "net_put", "dflow", "prem_flow", "call_prem_flow",
        "put_prem_flow", "vega_flow", "dflow_blk", "dflow_big", "dflow_small", "lotto_call",
        "crash_put", "rr25", "rr25_short", "term", "iv_atm", "share_blk", "share_big"]


def load_features():
    f = pd.read_parquet(os.path.join(REPO, "data", "DERIBIT_ETH_OPTFLOW_d.parquet"))
    f.index = pd.DatetimeIndex(f.index)
    f = f.loc[START:]
    f["iv_skew_rel"] = f["rr25"] / f["iv_atm"]
    f["log_contracts"] = np.log(f["contracts"])
    return f


def transforms(f, cols):
    out = {}
    for c in cols:
        s = f[c].astype(float)
        m7 = s.rolling(7, min_periods=5).mean()
        out[f"{c}"] = s
        out[f"{c}_m7"] = m7
        out[f"{c}_z180"] = (m7 - m7.rolling(180, min_periods=90).mean()) / m7.rolling(180, min_periods=90).std()
    return out


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    f = load_features()
    close = ek.daily()["Close"].loc[START:]
    ctrl = ek.trend_controls(ek.daily()["Close"]).loc[START:]
    feats = transforms(f, BASE + ["iv_skew_rel", "log_contracts"])
    feats = {k: v.reindex(close.index) for k, v in feats.items()}
    H = (1, 3, 7, 14)
    raw = ek.ic_table(feats, close, horizons=H, splits=SPL)
    par = ek.ic_table(feats, close, horizons=H, controls=ctrl, splits=SPL)
    raw.to_csv(os.path.join(HERE, "exp01_ic_raw.csv"))
    par.to_csv(os.path.join(HERE, "exp01_ic_partial.csv"))

    def fmt(t):
        cols = []
        for h in H:
            cols += [f"h{h}_IS_t", f"h{h}_OOS_t"]
        return t[cols].round(1)

    print("=== RAW IC t-stats (IS / OOS) ===")
    print(fmt(raw).to_string())
    print("\n=== PARTIAL IC t-stats (IS / OOS) ===")
    print(fmt(par).to_string())
    # pre-registered candidates
    rows = []
    for feat in par.index:
        for h in H:
            tis, too = par.loc[feat, f"h{h}_IS_t"], par.loc[feat, f"h{h}_OOS_t"]
            if abs(tis) >= 2:
                rows.append({"feature": feat, "h": h, "IC_IS": par.loc[feat, f"h{h}_IS"], "t_IS": tis,
                             "IC_OOS": par.loc[feat, f"h{h}_OOS"], "t_OOS": too,
                             "same_sign": np.sign(tis) == np.sign(too)})
    cand = pd.DataFrame(rows)
    print("\n=== candidates: |partial t_IS| >= 2 ===")
    print(cand.round(3).to_string(index=False) if len(cand) else "none")
    if len(cand):
        print("same-sign OOS share:", cand["same_sign"].mean().round(2), "of", len(cand),
              "| OOS |t|>=2 same sign:", int(((cand["t_OOS"].abs() >= 2) & cand["same_sign"]).sum()))
    # IS->OOS consistency of all partial t-stats
    for h in H:
        a, b = par[f"h{h}_IS_t"], par[f"h{h}_OOS_t"]
        print(f"h{h}: rank corr of partial t IS vs OOS = {a.corr(b, method='spearman'):+.2f}")
