"""weekend-gap-momentum — trade ETH in the direction of a large weekend move for the six hours
after the CME Sunday reopen.

Mechanism (past_research/spot-eth/weekend-gap-momentum/): the weekend window in which CME crypto
futures and every TradFi desk are shut (Friday 16:00 -> Sunday 17:00 Chicago) is ETH's thinnest
liquidity of the week. A large move over that window does NOT fill back ("CME gap fill" is
refuted, slope of the next-week return on the weekend move is positive), it CONTINUES over the first
hours of the new week (Sunday 22/23 UTC = Monday morning in Asia) as weekday participants
trade into it: next-6h slope +0.12 (t 2.8), and zero or negative for the same 49h -> 6h
regression ending at 23:00 UTC on any other weekday. It worked before CME listed ETH futures
(2017-21), so it is a week-start liquidity effect, not a CME mechanism -- which matters because
CME went 24/7 on 2026-05-29.

Rule: W = log P(reopen) - log P(Friday close); Wz = W / (sigma_1h * sqrt(hours in window)),
sigma_1h = std of hourly log returns over the 720 hours to the Friday close. If Wz > +z_entry
hold +size, if Wz < -z_entry hold -size, from the reopen for `hold_hours`; flat otherwise.
Needs the short leg (the long leg alone is negative out of sample) -> simulated book.

Bar convention (same as options-expiry-drift):
    * `close`: hourly Binance ETHUSDT closes indexed by bar OPEN time (UTC, tz-naive); the bar
      stamped t covers [t, t+1h) and its close is the price at t+1h;
    * the weight at index t is held over bar t+1 (close_t -> close_{t+1}), i.e. it is acted on
      at t+1h. The weight stamped (reopen - 1h) uses only the close of the bar that ends at the
      reopen, so the position is opened at the reopen print and closed hold_hours later.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def _chicago_to_utc(local_naive: pd.DatetimeIndex) -> pd.DatetimeIndex:
    return (pd.DatetimeIndex(local_naive)
            .tz_localize("America/Chicago", ambiguous=False, nonexistent="shift_forward")
            .tz_convert("UTC").tz_localize(None))


def weekend_windows(index: pd.DatetimeIndex) -> pd.DataFrame:
    """Friday CME close and Sunday CME reopen (UTC, tz-naive) for every weekend spanned by index."""
    fr = pd.date_range(index.min().normalize() - pd.Timedelta(days=7), index.max().normalize(), freq="W-FRI")
    return pd.DataFrame({"fri_close": _chicago_to_utc(fr + pd.Timedelta(hours=16)),
                         "reopen": _chicago_to_utc(fr + pd.Timedelta(days=2, hours=17))}, index=fr)


def target_weight(
    close: pd.Series,
    z_entry: float = 1.0,
    hold_hours: int = 6,
    size: float = 1.0,
    vol_hours: int = 720,
) -> pd.Series:
    """Target weight for ETH on hourly bars (see module docstring).

    Parameters
    ----------
    close : hourly ETHUSDT closes, index = bar OPEN time (UTC, tz-naive or tz-aware UTC).
    z_entry : |Wz| threshold for taking a position (1.0 = a one-sigma weekend).
    hold_hours : hours the position is held after the reopen.
    size : absolute weight while in a position (1.0 = 1x equity, long or short).
    vol_hours : trailing window (hours) of the hourly-return std that scales the weekend move.

    Returns
    -------
    pd.Series aligned to `close.index`, values in {-size, 0, +size}.
    """
    idx = pd.DatetimeIndex(close.index)
    if idx.tz is not None:
        idx = idx.tz_convert("UTC").tz_localize(None)
    c = pd.Series(np.asarray(close, dtype=float), index=idx)
    # price at time t = close of the bar that ENDS at t
    p_end = pd.Series(c.to_numpy(), index=idx + pd.Timedelta(hours=1))
    lp = np.log(p_end)
    sig = lp.diff().rolling(vol_hours, min_periods=vol_hours // 3).std()
    w = np.zeros(len(idx))
    held = idx + pd.Timedelta(hours=1)          # w[t] is held over [t+1h, t+2h)
    for _, row in weekend_windows(idx).iterrows():
        f, r = row["fri_close"], row["reopen"]
        if f not in lp.index or r not in lp.index or pd.isna(sig.get(f)):
            continue                              # missing print (venue outage) -> no trade
        W = lp[r] - lp[f]
        L = (r - f).total_seconds() / 3600
        z = W / (sig[f] * np.sqrt(L))
        if not np.isfinite(z) or abs(z) <= z_entry:
            continue
        side = size if z > 0 else -size
        w[(held >= r) & (held < r + pd.Timedelta(hours=hold_hours))] = side
    return pd.Series(w, index=close.index)
