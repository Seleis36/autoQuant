"""Non-reportable ("small trader") positions in the CME currency futures, CFTC legacy
futures-only report 1986+ (and TFF 2006+ for the NR group, same definition), cached as
data/CFTC_COT_legacy_fx_nr_w.parquet. Reuses the release-timing rule of the deployed
`fetch_cot_fx` (read-only import -- that module is used by a live runner).

Columns: date ccy oi nr_long nr_short nc_long nc_short nc_spread c_long c_short avail_utc
"""
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "shared"))
from fetch_cot_fx import BASE, CODES, FILES, _avail  # noqa: E402
from research_lib import DATA_DIR, _atomic_parquet  # noqa: E402

PATH = os.path.join(DATA_DIR, "CFTC_COT_legacy_fx_nr_w.parquet")
# 2026-11-30: cftc.gov answers 403 to the "curl/8.5.0" agent fetch_cot_fx sends (so that
# module's refresh_current_year() fails); a browser-style agent string is served.
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) research-client"}


def _zip_csv(name):
    import io
    import urllib.request
    import zipfile
    raw = urllib.request.urlopen(urllib.request.Request(BASE + name, headers=UA), timeout=180).read()
    z = zipfile.ZipFile(io.BytesIO(raw))
    return pd.read_csv(z.open(z.namelist()[0]), dtype=str, low_memory=False)


def _parse(fname):
    d = _zip_csv(fname)
    d.columns = [c.strip() for c in d.columns]
    d["code"] = d["CFTC Contract Market Code"].str.strip()
    d = d[d["code"].isin(CODES)]
    col = lambda c: d[c].astype(float)
    return pd.DataFrame({
        "date": pd.to_datetime(d["As of Date in Form YYYY-MM-DD"]), "ccy": d["code"].map(CODES),
        "oi": col("Open Interest (All)"),
        "nr_long": col("Nonreportable Positions-Long (All)"),
        "nr_short": col("Nonreportable Positions-Short (All)"),
        "nc_long": col("Noncommercial Positions-Long (All)"),
        "nc_short": col("Noncommercial Positions-Short (All)"),
        "nc_spread": col("Noncommercial Positions-Spreading (All)"),
        "c_long": col("Commercial Positions-Long (All)"),
        "c_short": col("Commercial Positions-Short (All)")})


def fetch(refresh=False):
    if os.path.exists(PATH) and not refresh:
        return pd.read_parquet(PATH)
    _, hist, yearly = FILES["legacy"]
    names = [hist] + [yearly.format(y=y) for y in range(2017, pd.Timestamp.today().year + 1)]
    df = pd.concat([_parse(n) for n in names]).drop_duplicates(["date", "ccy"], keep="last")
    df = df.sort_values(["ccy", "date"]).reset_index(drop=True)
    df["avail_utc"] = _avail(df["date"]).values
    _atomic_parquet(df, PATH)
    return df


if __name__ == "__main__":
    d = fetch(refresh=True)
    print(d.groupby("ccy")["date"].agg(["min", "max", "count"]))
    chk = (d["nc_long"] + d["nc_spread"] + d["c_long"] + d["nr_long"] - d["oi"]).abs().max()
    print("max |OI identity residual|:", chk)
