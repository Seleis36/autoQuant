"""Does the weekend move (CME closed) reverse during the following week?

For every weekend: W = log p(Sun CME open) - log p(Fri CME close). Forward returns from the
Sunday open to +1h .. +5d and to the next Friday close. Slope of forward return on W (and on the
vol-scaled W), with HAC t-stats, by era: pre-CME-ETH placebo, CME era, after the 24/7 switch,
and IS / OOS. Control: the same regression for 49-hour windows ending at the same clock time on
other weekdays (Tue/Wed/Thu), which captures ETH's generic short-horizon reversal.
"""
import numpy as np
import pandas as pd

from common import (CME_247, CME_ETH, IS_END, OOS_START, ek, lookup, price_at, weekends)

HZ = {"1h": 1, "6h": 6, "12h": 12, "24h": 24, "48h": 48, "72h": 72, "120h": 120}


def build(sym="ETHUSDT"):
    p = price_at(sym)
    wk = weekends()
    lp = np.log(p)
    a = lookup(lp, pd.DatetimeIndex(wk["fri_close"]))
    b = lookup(lp, pd.DatetimeIndex(wk["sun_open"]))
    df = pd.DataFrame(index=wk.index)
    df["W"] = b.to_numpy() - a.to_numpy()
    for k, h in HZ.items():
        df[f"f{k}"] = lookup(lp, pd.DatetimeIndex(wk["sun_open"] + pd.Timedelta(hours=h))).to_numpy() - b.to_numpy()
    df["fweek"] = lookup(lp, pd.DatetimeIndex(wk["next_fri"])).to_numpy() - b.to_numpy()
    # vol scale: trailing 30d std of hourly returns up to the Friday close, scaled to window length
    h = lp.resample("1h").last().diff()
    rv = h.rolling(24 * 30, min_periods=24 * 10).std()
    rvf = lookup(rv, pd.DatetimeIndex(wk["fri_close"])).to_numpy()
    L = (wk["sun_open"] - wk["fri_close"]).dt.total_seconds().to_numpy() / 3600
    df["Wz"] = df["W"] / (rvf * np.sqrt(L))
    df["pre_fri"] = a.to_numpy() - lookup(lp, pd.DatetimeIndex(wk["fri_close"] - pd.Timedelta(days=5))).to_numpy()
    return df


def slope(df, y, x="W"):
    d = df[[x, y]].dropna()
    if len(d) < 20:
        return np.nan, np.nan, len(d)
    b, t = ek._hac_t(d[y].to_numpy(), d[[x]].to_numpy(), lags=2)
    return b, t, len(d)


def eras(df):
    return {
        "pre-CME (17-09..21-02)": df.loc[:CME_ETH - pd.Timedelta(days=1)],
        "CME era (21-02..26-05)": df.loc[CME_ETH:CME_247 - pd.Timedelta(days=1)],
        "24/7 (26-05..)": df.loc[CME_247:],
        "IS (..2023)": df.loc[:IS_END],
        "OOS (2024..)": df.loc[OOS_START:],
        "Full": df,
    }


def control(sym="ETHUSDT", weekday_starts=(1, 2, 3)):
    """49h windows ending Tue/Wed/Thu 23:00 UTC -> next 120h, same regression."""
    p = price_at(sym)
    lp = np.log(p).resample("1h").last()
    rows = []
    for wd in weekday_starts:
        ends = lp.index[(lp.index.weekday == wd) & (lp.index.hour == 23)]
        Wc = lp.reindex(ends).to_numpy() - lp.reindex(ends - pd.Timedelta(hours=49)).to_numpy()
        f = lp.reindex(ends + pd.Timedelta(hours=120)).to_numpy() - lp.reindex(ends).to_numpy()
        f24 = lp.reindex(ends + pd.Timedelta(hours=24)).to_numpy() - lp.reindex(ends).to_numpy()
        rows.append(pd.DataFrame({"W": Wc, "f120h": f, "f24h": f24}, index=ends))
    return pd.concat(rows).sort_index()


if __name__ == "__main__":
    pd.set_option("display.width", 200)
    for sym in ("ETHUSDT", "BTCUSDT"):
        df = build(sym)
        df.to_csv(f"exp01_{sym}_weekends.csv")
        print(f"\n=== {sym}: slope of forward return on weekend move W (HAC t) ===")
        out = []
        for name, d in eras(df).items():
            r = {"era": name, "n": len(d.dropna(subset=["W"])), "sd_W": d["W"].std()}
            for y in ["f1h", "f6h", "f24h", "f48h", "f120h", "fweek"]:
                b, t, _ = slope(d, y)
                r[y] = f"{b:+.2f} ({t:+.1f})"
            b, t, _ = slope(d, "fweek", "Wz")
            r["fweek~Wz (bp/σ)"] = f"{b * 1e4:+.0f} ({t:+.1f})"
            out.append(r)
        print(pd.DataFrame(out).set_index("era").to_string())
        c = control(sym)
        print(f"--- control: 49h windows ending Tue/Wed/Thu 23 UTC -> next 24h / 120h ---")
        out = []
        for name, d in eras(c).items():
            r = {"era": name, "n": len(d.dropna())}
            for y in ["f24h", "f120h"]:
                b, t, _ = slope(d, y)
                r[y] = f"{b:+.2f} ({t:+.1f})"
            out.append(r)
        print(pd.DataFrame(out).set_index("era").to_string())
        # sign-split: mean next-week return after down vs up weekends
        print("--- mean fweek (bp) after weekend down / up / |Wz|>1 down / up ---")
        out = []
        for name, d in eras(df).items():
            out.append({"era": name,
                        "W<0": d.loc[d.W < 0, "fweek"].mean() * 1e4, "W>0": d.loc[d.W > 0, "fweek"].mean() * 1e4,
                        "Wz<-1": d.loc[d.Wz < -1, "fweek"].mean() * 1e4, "n_dn": int((d.Wz < -1).sum()),
                        "Wz>1": d.loc[d.Wz > 1, "fweek"].mean() * 1e4, "n_up": int((d.Wz > 1).sum()),
                        "all": d["fweek"].mean() * 1e4})
        print(pd.DataFrame(out).set_index("era").round(0).to_string())
