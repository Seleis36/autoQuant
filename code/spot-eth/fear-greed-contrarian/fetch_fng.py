"""Crypto Fear & Greed Index (alternative.me), daily since 2018-02-01, keyless.

    .venv/bin/python code/spot-eth/fear-greed-contrarian/fetch_fng.py

-> data/FEARGREED_d.parquet, index = the API's UTC-midnight stamp D (tz-naive), column `fng`
(0 = extreme fear, 100 = extreme greed). The value stamped D is published around 00:00 UTC on D
and covers the market up to then; research lags it to D+1 00:00 (one extra day) by default, see
exp01. Components per the provider: volatility 25 %, momentum/volume 25 %, social 15 %,
surveys 15 % (paused), BTC dominance 10 %, Google Trends 10 %."""
import json
import os
import urllib.request

import pandas as pd

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
OUT = os.path.join(REPO, "data", "FEARGREED_d.parquet")

req = urllib.request.Request("https://api.alternative.me/fng/?limit=0&format=json", headers={"User-Agent": "research-client/1.0"})
with urllib.request.urlopen(req, timeout=60) as r:
    data = json.loads(r.read())["data"]
df = pd.DataFrame(data)
df.index = pd.to_datetime(df["timestamp"].astype(int), unit="s")
s = df["value"].astype(float).sort_index().rename("fng")
s = s[~s.index.duplicated(keep="last")]
s.index.name = "date"
s.to_frame().to_parquet(OUT)
full = pd.date_range(s.index.min(), s.index.max(), freq="D")
print(f"{len(s)} rows {s.index.min()} -> {s.index.max()}, missing days: {len(full.difference(s.index))}")
