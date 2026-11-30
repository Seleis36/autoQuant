"""Daily G10 panel on `=X` rows from Dukascopy daily candles: currency-space returns,
traded volume and the half-spread at the 00:00 UTC print.

Why not `=X` alone: it has no volume and no bid/ask, and before 2010-08 Yahoo's FX rows
are not the 00:00 UTC quote at all (EURUSD monthly return correlation with the Dukascopy
00:00 UTC mid is about 0 from Jan to Jul 2010, then 0.9-1.0). Dukascopy candles carry
their own UTC stamps, so the 00:00 UTC print, its volume and its spread are measured.

Row convention = `=X`: row R is the quote at 00:00 UTC on R. Its return covers the
candles since the previous row (the Monday row spans Friday + weekend + Sunday evening).
Currency space: positive = the currency appreciates vs USD (USD-based pairs inverted).
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "shared"))
from fetch_duka_daily import load_daily, on_fx_rows  # noqa: E402
from fx_panel import load_px  # noqa: E402

PAIRS = {"EUR": ("EURUSD", 1), "GBP": ("GBPUSD", 1), "JPY": ("USDJPY", -1), "AUD": ("AUDUSD", 1),
         "CAD": ("USDCAD", -1), "CHF": ("USDCHF", -1), "NZD": ("NZDUSD", 1),
         "NOK": ("USDNOK", -1), "SEK": ("USDSEK", -1)}
G7 = ["EUR", "GBP", "JPY", "AUD", "CAD", "CHF", "NZD"]
G9 = G7 + ["NOK", "SEK"]


def rows_index(start="2010-01-01"):
    """The `=X` row calendar (rows where at least one of the 7 majors moved)."""
    return load_px(start).index


def load_panel(ccys=G9, idx=None):
    idx = rows_index() if idx is None else idx
    ret, vol, hs, mid = {}, {}, {}, {}
    for c in ccys:
        sym, s = PAIRS[c]
        o = on_fx_rows(load_daily(sym), idx)
        m = (o["Mid"] if s > 0 else 1.0 / o["Mid"]).ffill()   # no live candle -> no move
        mid[c] = m
        ret[c] = m.pct_change(fill_method=None)
        vol[c] = o["Vol"]
        hs[c] = o["HalfSpreadBps"]
    f = lambda d: pd.DataFrame(d)[ccys]
    return {"mid": f(mid), "ret": f(ret), "vol": f(vol), "hs": f(hs)}


def abnormal_volume(vol, win=20, dow=False):
    """log V_R minus the mean log V of the previous `win` rows (rows with V > 0).
    dow=True also removes each weekday's average abnormal volume over the trailing year
    (the Monday row carries the Sunday candle, Friday sessions are thinner)."""
    lv = np.log(vol.where(vol > 0))
    av = lv - lv.shift(1).rolling(win, min_periods=win // 2).mean()
    if dow:
        wd = pd.Series(av.index.dayofweek, index=av.index)
        adj = av.copy() * np.nan
        for d in range(7):
            m = wd == d
            if m.any():
                adj[m] = av[m].shift(1).rolling(52, min_periods=20).mean()
        av = av - adj
    return av
