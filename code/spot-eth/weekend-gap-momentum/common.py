"""Weekend calendar for weekend-gap-momentum.

The "weekend" is the window in which CME crypto futures did not trade: Friday 16:00 Chicago
time (CME close) to Sunday 17:00 Chicago time (CME reopen). Converted to UTC with the
America/Chicago DST rules, so it is 21:00 / 22:00 UTC Friday and 22:00 / 23:00 UTC Sunday.
The calendar is a pure function of the date -- nothing here looks ahead.

Dates that matter:
  * CME BTC futures launched 2017-12-17, CME ETH futures 2021-02-08 -- before that there was no
    ETH "gap" (the pre-2021 sample is a natural placebo for a CME-specific mechanism);
  * CME crypto futures went 24/7 on 2026-05-29 -- after that no gap forms at all.
Prices: Binance ETHUSDT 1m close, p(t) = close of the minute bar that ENDS at t.
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "code", "spot-eth", "shared"))
import evalkit as ek  # noqa: E402,F401
from ethdata import load_bars, rl  # noqa: E402,F401

START = "2017-09-01"
IS_END, OOS_START = "2023-12-31 23:59:59", "2024-01-01"
CME_ETH = pd.Timestamp("2021-02-08")
CME_BTC = pd.Timestamp("2017-12-17")
CME_247 = pd.Timestamp("2026-05-29")


def price_at(symbol="ETHUSDT", start="2017-08-17"):
    c = load_bars(symbol, "1m", start=start)["Close"]
    c.index = c.index + pd.Timedelta(minutes=1)
    return c


def chicago_to_utc(local_naive):
    return (pd.DatetimeIndex(local_naive).tz_localize("America/Chicago", ambiguous=False,
                                                       nonexistent="shift_forward")
            .tz_convert("UTC").tz_localize(None))


def weekends(start=START, end=None):
    """DataFrame indexed by Friday date: fri_close (UTC), sun_open (UTC), and the following
    week's Friday close (UTC), all as tz-naive UTC timestamps."""
    end = pd.Timestamp(end or pd.Timestamp.now("UTC").tz_localize(None))
    fr = pd.date_range(start, end, freq="W-FRI")
    fri_close = chicago_to_utc(fr + pd.Timedelta(hours=16))
    sun_open = chicago_to_utc(fr + pd.Timedelta(days=2, hours=17))
    next_fri = chicago_to_utc(fr + pd.Timedelta(days=7, hours=16))
    df = pd.DataFrame({"fri_close": fri_close, "sun_open": sun_open, "next_fri": next_fri}, index=fr)
    return df[df["next_fri"] <= end]


def lookup(p, ts):
    """Last price at or before each timestamp in ts (asof)."""
    return pd.Series(p.reindex(p.index.union(ts)).ffill().loc[ts].to_numpy(), index=ts)
