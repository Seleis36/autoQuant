"""Daily ETH option-flow and trade-implied-vol features from the Deribit trade archive.

    .venv/bin/python code/spot-eth/options-flow-sentiment/build_features.py

Reads data/ticks/deribit/options/ETH/<YYYY-MM>.parquet (fetch_deribit_options.py) and writes
data/DERIBIT_ETH_OPTFLOW_d.parquet, one row per UTC day D built only from trades stamped in
[D 00:00, D+1 00:00). Row D is therefore observable at D+1 00:00 UTC -- the same instant the
Binance daily bar D closes -- which is the evalkit convention (weight at D held over bar D+1).

Per trade: expiry = instrument date at 08:00 UTC, tau in years, Black-Scholes delta and vega
from the trade's own IV with S = Deribit index price, r = 0 (Deribit quotes IV against the
expiry's futures; the basis error on delta is < 0.01 for 30-day options and is ignored).
Sign s = +1 if the taker bought, -1 if the taker sold.
"""
import glob
import os

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SRC = os.path.join(ROOT, "data", "ticks", "deribit", "options", "ETH")
OUT = os.path.join(ROOT, "data", "DERIBIT_ETH_OPTFLOW_d.parquet")
YEAR = 365.0 * 86400 * 1000


def enrich(df):
    parts = df["instrument"].str.split("-", expand=True)
    exp = pd.to_datetime(parts[1], format="%d%b%y") + pd.Timedelta(hours=8)
    K = parts[2].astype(float)
    call = parts[3] == "C"
    ts = pd.to_datetime(df["ts"], unit="ms")
    tau = (exp - ts).dt.total_seconds().to_numpy() * 1000 / YEAR
    tau = np.clip(tau, 1 / (365 * 24), None)
    S = df["index_price"].to_numpy(float)
    sig = df["iv"].to_numpy(float) / 100
    ok = (sig > 0.05) & (sig < 5) & (S > 0)
    sig = np.where(ok, sig, np.nan)
    d1 = (np.log(S / K.to_numpy()) + 0.5 * sig ** 2 * tau) / (sig * np.sqrt(tau))
    delta = np.where(call, norm.cdf(d1), norm.cdf(d1) - 1)
    vega = S * norm.pdf(d1) * np.sqrt(tau) / 100        # USD per vol point per contract
    s = np.where(df["buy"].to_numpy(), 1.0, -1.0)
    amt = df["amount"].to_numpy(float)
    out = pd.DataFrame({
        "day": ts.dt.floor("D"), "call": call.to_numpy(), "tau": tau, "delta": delta, "vega": vega,
        "iv": sig * 100, "s": s, "amt": amt, "block": df["block"].to_numpy(),
        "usd": df["price"].to_numpy(float) * S * amt,          # premium paid, USD
        "notional": S * amt,
    })
    return out


def _wmean(x, w):
    m = np.isfinite(x) & np.isfinite(w) & (w > 0)
    return np.nan if m.sum() == 0 else float(np.sum(x[m] * w[m]) / np.sum(w[m]))


def day_features(g):
    d, s, a, c = g["delta"].to_numpy(), g["s"].to_numpy(), g["amt"].to_numpy(), g["call"].to_numpy()
    tau, iv, usd, blk = g["tau"].to_numpy(), g["iv"].to_numpy(), g["usd"].to_numpy(), g["block"].to_numpy()
    vega = g["vega"].to_numpy()
    fin = np.isfinite(d)
    ad = np.abs(np.where(fin, d, 0)) * a
    f = {}
    f["n"] = len(g)
    f["contracts"] = a.sum()
    f["usd_prem"] = usd.sum()
    f["pcr_vol"] = a[~c].sum() / max(a.sum(), 1e-9)
    buy = s > 0
    f["pcr_buy"] = a[buy & ~c].sum() / max(a[buy].sum(), 1e-9)            # Pan-Poteshman, no open/close tag
    f["net_call"] = (s * a)[c].sum() / max(a[c].sum(), 1e-9)
    f["net_put"] = (s * a)[~c].sum() / max(a[~c].sum(), 1e-9)
    f["dflow"] = np.nansum(s * d * a) / max(ad.sum(), 1e-9)                 # net delta bought / |delta| traded
    f["dflow_eth"] = np.nansum(s * d * a)
    f["prem_flow"] = (s * usd).sum() / max(usd.sum(), 1e-9)                # net premium bought
    f["call_prem_flow"] = (s * usd)[c].sum() / max(usd.sum(), 1e-9)
    f["put_prem_flow"] = (s * usd)[~c].sum() / max(usd.sum(), 1e-9)
    f["vega_flow"] = np.nansum(s * vega * a) / max(np.nansum(vega * a), 1e-9)
    big = g["notional"].to_numpy() >= 250_000
    for tag, m in (("blk", blk), ("big", big), ("small", ~big & ~blk)):
        f[f"dflow_{tag}"] = np.nansum((s * d * a)[m]) / max(ad[m].sum(), 1e-9) if m.any() else np.nan
        f[f"share_{tag}"] = ad[m].sum() / max(ad.sum(), 1e-9)
    # finer notional buckets (non-block): who is on the taker side
    notl = g["notional"].to_numpy()
    for tag, lo, hi in (("lt10k", 0, 1e4), ("10_50k", 1e4, 5e4), ("50_250k", 5e4, 2.5e5)):
        m = (notl >= lo) & (notl < hi) & ~blk
        f[f"dflow_{tag}"] = np.nansum((s * d * a)[m]) / max(ad[m].sum(), 1e-9) if m.any() else np.nan
        f[f"prem_{tag}"] = (s * usd)[m].sum() / max(usd[m].sum(), 1e-9) if m.any() else np.nan
    # lottery demand: short-dated OTM call buying share of call volume
    otm_c = c & fin & (d > 0.05) & (d < 0.25) & (tau < 30 / 365)
    f["lotto_call"] = (s * a)[otm_c].sum() / max(a[c].sum(), 1e-9)
    otm_p = ~c & fin & (d < -0.05) & (d > -0.25) & (tau < 30 / 365)
    f["crash_put"] = (s * a)[otm_p].sum() / max(a[~c].sum(), 1e-9)
    # trade-implied vol surface points (volume-weighted)
    m30 = (tau > 7 / 365) & (tau < 60 / 365)
    atm = fin & (np.abs(d) > 0.4) & (np.abs(d) < 0.6)
    f["iv_atm"] = _wmean(iv[atm & m30], a[atm & m30])
    c25 = fin & c & (d > 0.15) & (d < 0.35) & m30
    p25 = fin & ~c & (d < -0.15) & (d > -0.35) & m30
    f["iv_c25"], f["iv_p25"] = _wmean(iv[c25], a[c25]), _wmean(iv[p25], a[p25])
    f["n_c25"], f["n_p25"] = int(c25.sum()), int(p25.sum())
    sh = tau < 10 / 365
    lg = (tau > 30 / 365) & (tau < 120 / 365)
    f["iv_atm_short"] = _wmean(iv[atm & sh], a[atm & sh])
    f["iv_atm_long"] = _wmean(iv[atm & lg], a[atm & lg])
    c25s = fin & c & (d > 0.15) & (d < 0.35) & sh
    p25s = fin & ~c & (d < -0.15) & (d > -0.35) & sh
    f["iv_c25_short"], f["iv_p25_short"] = _wmean(iv[c25s], a[c25s]), _wmean(iv[p25s], a[p25s])
    return pd.Series(f)


def main():
    files = sorted(glob.glob(os.path.join(SRC, "*.parquet")))
    rows = []
    for fp in files:
        df = pd.read_parquet(fp)
        if df.empty:
            continue
        e = enrich(df)
        rows.append(e.groupby("day").apply(day_features))
        print(os.path.basename(fp), len(df), flush=True)
    out = pd.concat(rows).sort_index()
    out = out[~out.index.duplicated(keep="last")]
    out["rr25"] = out["iv_c25"] - out["iv_p25"]
    out["rr25_short"] = out["iv_c25_short"] - out["iv_p25_short"]
    out["term"] = out["iv_atm_short"] - out["iv_atm_long"]
    out.index.name = "date"
    out.to_parquet(OUT)
    print(out.tail(3).T)


if __name__ == "__main__":
    main()
