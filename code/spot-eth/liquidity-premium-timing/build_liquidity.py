"""Daily ETH spot liquidity measures from the Binance 1m store (ETHUSDT, 2017-08 ->).

    .venv/bin/python code/spot-eth/liquidity-premium-timing/build_liquidity.py

Writes data/ETHUSDT_liquidity_d.parquet, row D = UTC day D (known at D+1 00:00, i.e. at the close
of Binance daily bar D). Columns:
  amihud     median over 5m bars of |r_5m| / quote volume_5m  (x 1e9; price impact per $)
  amihud_d   |r_day| / quote volume_day (x 1e9)
  kyle       slope of r_5m on signed taker flow_5m (2*taker-buy quote vol - quote vol), x 1e9
  kyle_r2    R^2 of that regression (share of 5m variance explained by order flow)
  cs_spread  Corwin-Schultz high-low spread from consecutive 1h bars, daily mean (bp)
  qv         quote volume (USD) ; n = trades ; avg_trade = qv / n
  rv5        realised vol from 5m returns (daily, not annualised)
  flow_imb   (taker buy - taker sell) / total quote volume
"""
import os
import sys

import numpy as np
import pandas as pd

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "code", "shared"))
from bars import load_bars, resample_bars  # noqa: E402

OUT = os.path.join(REPO, "data", "ETHUSDT_liquidity_d.parquet")


def main(sym="ETHUSDT"):
    m = load_bars(sym, "5m", resample_from="1m")
    r = np.log(m["Close"]).diff()
    r[m.index.to_series().diff() != pd.Timedelta(minutes=5)] = np.nan     # no returns across gaps
    qv = m["qv"].astype(float)
    sf = 2 * m["tq"].astype(float) - qv
    day = m.index.floor("D")
    df = pd.DataFrame({"r": r, "qv": qv, "sf": sf, "absr_qv": r.abs() / qv.replace(0, np.nan)}, index=m.index)
    df["day"] = day
    ok = df.dropna(subset=["r", "sf"])
    g = ok.groupby("day")
    n = g.size()
    sr, ss, srs, sss, srr = g["r"].sum(), g["sf"].sum(), (ok.r * ok.sf).groupby(ok.day).sum(), (ok.sf ** 2).groupby(ok.day).sum(), (ok.r ** 2).groupby(ok.day).sum()
    cov = srs / n - (sr / n) * (ss / n)
    vs = sss / n - (ss / n) ** 2
    vr = srr / n - (sr / n) ** 2
    out = pd.DataFrame(index=n.index)
    out["kyle"] = cov / vs * 1e9
    out["kyle_r2"] = cov ** 2 / (vs * vr)
    out["amihud"] = g["absr_qv"].median() * 1e9      # median: zero-volume 5m bars explode a mean
    out["rv5"] = np.sqrt(srr)
    out["n5"] = n
    d = load_bars(sym, "1d", resample_from="1m")
    out["qv"] = d["qv"].reindex(out.index)
    out["n"] = d["n"].reindex(out.index)
    out["avg_trade"] = out["qv"] / out["n"]
    out["flow_imb"] = (2 * d["tq"] - d["qv"]).reindex(out.index) / out["qv"]
    rd = np.log(d["Close"]).diff()
    out["amihud_d"] = (rd.abs() / d["qv"]).reindex(out.index) * 1e9
    # Corwin-Schultz on consecutive 1h bars
    h = load_bars(sym, "1h", resample_from="1m")
    hl = np.log(h["High"] / h["Low"]) ** 2
    beta = hl + hl.shift(1)
    gamma = np.log(np.maximum(h["High"], h["High"].shift(1)) / np.minimum(h["Low"], h["Low"].shift(1))) ** 2
    k = 3 - 2 * np.sqrt(2)
    alpha = (np.sqrt(2 * beta) - np.sqrt(beta)) / k - np.sqrt(gamma / k)
    S = (2 * (np.exp(alpha) - 1) / (1 + np.exp(alpha))).clip(lower=0)
    out["cs_spread"] = (S * 1e4).groupby(S.index.floor("D")).mean().reindex(out.index)
    out = out[out["n5"] >= 200]                       # drop days with large outages
    out.index.name = "date"
    out.to_parquet(OUT)
    print(out.describe().T.round(4))


if __name__ == "__main__":
    main()
