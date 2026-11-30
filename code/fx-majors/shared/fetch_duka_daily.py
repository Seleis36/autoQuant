"""Daily bid/ask candles (with Dukascopy's own traded volume) for G10 pairs.

Why: Yahoo's `=X` has no volume and its CME futures continuations (`6E=F` ...) carry
corrupted volume -- after some rolls the series stays on the expired contract for weeks
(6J=F Sep-Nov 2026 shows 9-1,800 contracts/day against a normal ~80k). Dukascopy serves
one file per pair, side and YEAR holding every UTC-day candle, so 2010-2025 for nine
pairs is ~290 requests.

Wire format (checked 2026-11-30):
    {BASE}/{SYM}/{YYYY}/{BID|ASK}_candles_day_1.bi5
    LZMA -> 24-byte records `>IIIIIf` = (sec_from_year_start, open, close, low, high, vol)
The candle stamped D covers UTC day D, i.e. [00:00, 24:00) UTC; its close is the quote
at 00:00 UTC on D+1 -- the same instant as the `=X` row stamped D+1. Weekend days are
flat zero-volume candles (Sunday carries the ~21:00-24:00 UTC reopen) and are kept;
callers drop them.

The current year has no yearly file until it ends: it is rebuilt from the monthly
hourly-candle files (`fetch_duka_hourly.fetch_month`, raw cache shared) and, for the
current month, from per-day minute candles.

Output: data/<SYM>_duka_1d.parquet, index = UTC day (tz-naive), columns
    BidOpen BidHigh BidLow BidClose AskOpen AskHigh AskLow AskClose BidVol AskVol
Raw year files: data/_duka_1d_raw/ (resumable).
"""
import datetime as dt
import lzma
import os
import struct
import sys
import time

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fetch_duka_hourly import BASE, DATA, _digits, _get, fetch_month, decode  # noqa: E402

RAW = os.path.join(DATA, "_duka_1d_raw")
REC = struct.Struct(">IIIIIf")
PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "NZDUSD",
         "USDNOK", "USDSEK"]


def _decode_year(raw, sym, year, side):
    n = len(raw) // REC.size
    if not n:
        return pd.DataFrame()
    rows = [REC.unpack_from(raw, i * REC.size) for i in range(n)]
    df = pd.DataFrame(rows, columns=["t", "o", "c", "l", "h", "v"])
    idx = pd.Timestamp(f"{year}-01-01") + pd.to_timedelta(df["t"], unit="s")
    k = 10 ** _digits(sym)
    p = side.capitalize()
    out = pd.DataFrame({f"{p}Open": df["o"] / k, f"{p}High": df["h"] / k, f"{p}Low": df["l"] / k,
                        f"{p}Close": df["c"] / k, f"{p}Vol": df["v"].astype(float)})
    out.index = pd.DatetimeIndex(idx)
    return out


def fetch_year(sym, year, side):
    os.makedirs(RAW, exist_ok=True)
    path = os.path.join(RAW, f"{sym}_{year}_{side}.bin")
    if os.path.exists(path):
        return open(path, "rb").read()
    blob = _get(f"{BASE}/{sym}/{year}/{side}_candles_day_1.bi5")
    raw = lzma.decompress(blob) if blob else b""
    with open(path + ".tmp", "wb") as fh:
        fh.write(raw)
    os.replace(path + ".tmp", path)
    time.sleep(1.0)
    return raw


def _hourly_to_daily(h, side):
    p = side.capitalize()
    g = h.groupby(h.index.normalize())
    out = pd.DataFrame({f"{p}Open": g[f"{p}Open"].first(), f"{p}High": g[f"{p}High"].max(),
                        f"{p}Low": g[f"{p}Low"].min(), f"{p}Close": g[f"{p}Close"].last(),
                        f"{p}Vol": g[f"{p}Vol"].sum()})
    return out


def current_year(sym, year):
    """Daily candles for an unfinished year from monthly hourly files (complete months
    only; the running month is left out rather than half-filled)."""
    today = dt.date.today()
    fr = []
    for m in range(1, 13):
        if (year, m) >= (today.year, today.month):
            break
        b = decode(fetch_month(sym, year, m, "BID"), sym, year, m, "BID")
        a = decode(fetch_month(sym, year, m, "ASK"), sym, year, m, "ASK")
        if len(b) and len(a):
            fr.append(b.join(a, how="inner"))
    if not fr:
        return pd.DataFrame()
    h = pd.concat(fr).sort_index()
    return _hourly_to_daily(h, "bid").join(_hourly_to_daily(h, "ask"))


def build(sym, start=2010, end=None):
    end = end or dt.date.today().year
    fr = []
    for y in range(start, end + 1):
        if y == dt.date.today().year:
            fr.append(current_year(sym, y))
            continue
        b = _decode_year(fetch_year(sym, y, "BID"), sym, y, "BID")
        a = _decode_year(fetch_year(sym, y, "ASK"), sym, y, "ASK")
        if len(b) and len(a):
            fr.append(b.join(a, how="inner"))
    df = pd.concat([f for f in fr if len(f)]).sort_index()
    df = df[~df.index.duplicated(keep="last")]
    out = os.path.join(DATA, f"{sym}_duka_1d.parquet")
    df.to_parquet(out + f".{os.getpid()}.tmp")
    os.replace(out + f".{os.getpid()}.tmp", out)          # readers never see a partial file
    return df


def load_daily(sym):
    return pd.read_parquet(os.path.join(DATA, f"{sym}_duka_1d.parquet"))


def on_fx_rows(d, fx_index):
    """Aggregate UTC-day candles onto `=X` rows. Row R is the quote at 00:00 UTC on R, so
    it closes candle R-1; the Monday row closes the Sunday candle and its period spans the
    Friday + Saturday + Sunday candles. Per row: Mid (mid close at the row's 00:00 UTC),
    Ret (mid return since the previous row), Vol (bid + ask volume summed over the row's
    candles), HalfSpreadBps (half the ask-bid gap at the row's 00:00 UTC print), Ticks
    (number of non-empty candles). Candles after the last row are dropped."""
    d = d.copy()
    d["Vol"] = d["BidVol"] + d["AskVol"]
    d["Mid"] = (d["BidClose"] + d["AskClose"]) / 2
    d["HS"] = (d["AskClose"] - d["BidClose"]) / d["Mid"] * 1e4 / 2
    live = d["Vol"] > 0
    rows = pd.DatetimeIndex(fx_index).sort_values()
    end = d.index + pd.Timedelta(days=1)                 # the instant the candle closes
    pos = rows.searchsorted(end, side="left")            # first row stamped >= close
    ok = pos < len(rows)
    key = pd.Series(rows[pos[ok]], index=d.index[ok])
    dd = d[ok].assign(row=key.values)
    g = dd.groupby("row")
    last_live = dd[live[ok].values].groupby("row")
    out = pd.DataFrame({"Mid": last_live["Mid"].last(), "HalfSpreadBps": last_live["HS"].last(),
                        "Vol": g["Vol"].sum(), "Ticks": last_live["Vol"].count()})
    out = out.reindex(rows)
    out["Ret"] = out["Mid"].pct_change(fill_method=None)
    return out


def prefetch(syms, start=2010, workers=6):
    """Download every raw year file (and the current year's month files) in parallel.
    Idempotent; the feed throttles per request, so a small pool is several times faster."""
    import concurrent.futures as cf
    today = dt.date.today()
    jobs = [(fetch_year, (s, y, side)) for y in range(start, today.year)
            for s in syms for side in ("BID", "ASK")]
    jobs += [(fetch_month, (s, today.year, m, side)) for m in range(1, today.month)
             for s in syms for side in ("BID", "ASK")]
    with cf.ThreadPoolExecutor(workers) as ex:
        for k, _ in enumerate(ex.map(lambda j: j[0](*j[1]), jobs)):
            if k % 25 == 0:
                print(f"  {k}/{len(jobs)} files", flush=True)


if __name__ == "__main__":
    syms = sys.argv[1].split(",") if len(sys.argv) > 1 else PAIRS
    prefetch(syms)
    for s in syms:
        d = build(s)
        print(s, d.index.min().date(), d.index.max().date(), len(d), flush=True)
