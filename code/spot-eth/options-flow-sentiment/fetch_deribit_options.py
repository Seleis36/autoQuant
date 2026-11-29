"""Every Deribit ETH option trade since the 2019-03 launch, from the keyless history API.

    .venv/bin/python code/spot-eth/options-flow-sentiment/fetch_deribit_options.py [--start 2019-03-01] [--workers 6]

Source: https://history.deribit.com/api/v2/public/get_last_trades_by_currency_and_time
(currency=ETH, kind=option, include_old=true, sorting=asc, 1000 trades per page).

Storage (tick store, not the flat cache -- these are trades):
    data/ticks/deribit/options/ETH/<YYYY-MM>.parquet
Columns: ts (ms, int64, trade time UTC), instrument (str, e.g. ETH-28JUN19-170-C), price
(option premium in ETH), mark_price, iv (trade implied vol, %), index_price (USD), buy (bool:
True = the TAKER bought), amount (contracts = ETH notional), block (bool: block trade),
trade_id (str).

Resumable: a month whose parquet exists is skipped unless it is the current or previous
calendar month (still growing / possibly partial). Days are fetched in parallel; pages within
a day are sequential, advancing start_timestamp to the last stamp seen and de-duplicating
on trade_id.
"""
import argparse
import json
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT = os.path.join(ROOT, "data", "ticks", "deribit", "options", "ETH")
URL = ("https://history.deribit.com/api/v2/public/get_last_trades_by_currency_and_time"
       "?currency=ETH&kind=option&include_old=true&sorting=asc&count=1000"
       "&start_timestamp={s}&end_timestamp={e}")
UA = {"User-Agent": "research-client/1.0"}


def _get(url, tries=8):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())["result"]
        except Exception as exc:  # noqa: BLE001
            wait = min(60, 2 ** k)
            print(f"  retry {k + 1} after {exc!r}; sleep {wait}s", file=sys.stderr, flush=True)
            time.sleep(wait)
    raise RuntimeError(f"failed: {url}")


def fetch_day(day):
    s = int(pd.Timestamp(day).value // 10**6)
    e = s + 86_400_000 - 1
    rows, seen, cur = [], set(), s
    while True:
        res = _get(URL.format(s=cur, e=e))
        tr = res["trades"]
        new = [t for t in tr if t["trade_id"] not in seen]
        for t in new:
            seen.add(t["trade_id"])
            rows.append((t["timestamp"], t["instrument_name"], t["price"], t.get("mark_price"),
                         t.get("iv"), t.get("index_price"), t["direction"] == "buy",
                         t["amount"], "block_trade_id" in t, t["trade_id"]))
        if not res["has_more"] or not tr:
            break
        last = tr[-1]["timestamp"]
        if not new and last == cur:      # >1000 trades on one ms stamp: step past it
            last += 1
        cur = last
    return rows


def fetch_month(month, workers):
    m0 = pd.Timestamp(month)
    days = pd.date_range(m0, m0 + pd.offsets.MonthEnd(0), freq="D")
    days = [d for d in days if d <= pd.Timestamp.now("UTC").tz_localize(None).normalize()]
    with ThreadPoolExecutor(workers) as ex:
        parts = list(ex.map(fetch_day, days))
    rows = [r for p in parts for r in p]
    df = pd.DataFrame(rows, columns=["ts", "instrument", "price", "mark_price", "iv",
                                     "index_price", "buy", "amount", "block", "trade_id"])
    df = df.drop_duplicates("trade_id").sort_values("ts").reset_index(drop=True)
    for c in ("price", "mark_price", "iv", "index_price", "amount"):
        df[c] = df[c].astype("float32")
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2019-03-01")
    ap.add_argument("--end", default=None)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    now = pd.Timestamp.now("UTC").tz_localize(None)
    months = pd.date_range(pd.Timestamp(a.start).to_period("M").to_timestamp(),
                           pd.Timestamp(a.end or now), freq="MS")
    fresh = {now.to_period("M"), (now - pd.offsets.MonthBegin(1)).to_period("M")}
    for m in months:
        path = os.path.join(OUT, f"{m:%Y-%m}.parquet")
        if os.path.exists(path) and m.to_period("M") not in fresh:
            continue
        t0 = time.time()
        df = fetch_month(m, a.workers)
        tmp = path + ".tmp"
        df.to_parquet(tmp, index=False, compression="zstd")
        os.replace(tmp, path)
        print(f"{m:%Y-%m}: {len(df):,} trades in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
