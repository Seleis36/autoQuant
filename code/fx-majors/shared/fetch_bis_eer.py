"""BIS effective exchange rates (monthly), cached flat as data/BIS_EER_<type><basket>_m.parquet.

    WS_EER key  M.{R|N}.{N|B}.{area}   R = real (CPI-deflated), N = nominal;
                                        N = narrow basket (27 economies, 1964+),
                                        B = broad basket (64 economies, 1994+)

Index = first day of the observation month. A higher value = the currency is stronger
(in real terms for R). The month-M value is a monthly average and is published around
the middle of month M+1 (checked 2026-11-30: October 2026 was already out), so it is
safely known at the END of M+1 -- use `macro_data.available_monthly(df, lag_months=1)`.
Values are revised slightly when CPI or trade weights are revised; the revisions are
tiny next to the 5-10 year deviations a value signal uses.
"""
import io
import os
import sys
import urllib.request

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
DATA = os.path.join(REPO, "data")
sys.path.insert(0, os.path.join(REPO, "code", "shared"))
from research_lib import _atomic_parquet  # noqa: E402

AREA = {"USD": "US", "EUR": "XM", "GBP": "GB", "JPY": "JP", "AUD": "AU", "CAD": "CA",
        "CHF": "CH", "NZD": "NZ", "NOK": "NO", "SEK": "SE", "DEM": "DE"}
UA = {"User-Agent": "autoquant-research/1.0"}


def bis_eer(kind="R", basket="N", refresh=False):
    path = os.path.join(DATA, f"BIS_EER_{kind}{basket}_m.parquet")
    if refresh or not os.path.exists(path):
        keys = "+".join(AREA.values())
        url = f"https://stats.bis.org/api/v1/data/WS_EER/M.{kind}.{basket}.{keys}?format=csv"
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
            raw = r.read()
        d = pd.read_csv(io.BytesIO(raw), usecols=["REF_AREA", "TIME_PERIOD", "OBS_VALUE"])
        w = d.pivot_table(index="TIME_PERIOD", columns="REF_AREA", values="OBS_VALUE")
        w.index = pd.to_datetime(w.index)
        w = w.rename(columns={v: k for k, v in AREA.items()})[list(AREA)]
        _atomic_parquet(w.sort_index(), path)
    return pd.read_parquet(path)


if __name__ == "__main__":
    for k, b in [("R", "N"), ("R", "B"), ("N", "N")]:
        w = bis_eer(k, b, refresh=True)
        print(k, b, w.index.min().date(), w.index.max().date(), w.shape)
