"""Earnings-date delay events (Johnson & So 2018) from data/SP500_earnings_dates.parquet.

For each announcement k of a ticker (after de-duplicating prints < 45 days apart):
    expected_k = D_{k-4} + 364 days  (same fiscal quarter a year earlier, same weekday)
    delay_k    = D_k - expected_k (calendar days)
requires 330 <= D_k - D_{k-4} <= 400 (a regular quarterly cadence) and D_{k-1} < expected_k - 21.
Reaction bar: BMO / unknown-hour -> first session >= D_k ; AMC (hour >= 16) -> first session > D_k.
The PIT trigger for a late announcer is the first session >= expected_k + grace at which the
reaction bar has not yet occurred -- it needs only the *absence* of a print, never D_k itself."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); U = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(U, "shared")); sys.path.insert(0, os.path.join(U, "..", "shared"))
from earnings import load_earnings


def delay_events(sessions, E=None):
    E = load_earnings() if E is None else E
    E = E.sort_values(["ticker", "date"]).copy()
    E["gap"] = E.groupby("ticker")["date"].diff().dt.days
    E = E[(E.gap.isna()) | (E.gap >= 45)].copy()
    E = E[E.date <= sessions[-1] + pd.Timedelta(days=1)]
    g = E.groupby("ticker")["date"]
    E["d4"] = g.shift(4); E["d1"] = g.shift(1)
    E = E.dropna(subset=["d4"])
    E["span"] = (E.date - E.d4).dt.days
    E = E[(E.span >= 330) & (E.span <= 400)].copy()
    E["expected"] = E.d4 + pd.Timedelta(days=364)
    E = E[E.d1 < E.expected - pd.Timedelta(days=21)].copy()
    E["delay"] = (E.date - E.expected).dt.days
    i_ge = sessions.searchsorted(E["date"].values, side="left")
    i_gt = sessions.searchsorted(E["date"].values, side="right")
    E["rpos"] = np.where(E["hour"].values >= 16, i_gt, i_ge)
    E["epos"] = sessions.searchsorted(E["expected"].values, side="left")
    return E[E.rpos < len(sessions)].reset_index(drop=True)
