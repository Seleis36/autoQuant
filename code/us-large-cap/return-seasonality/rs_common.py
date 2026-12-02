"""Monthly return panel 1990+ for the S&P 500 names (pre-2010 store chained to the panel on
returns) and the same-calendar-month seasonality signals."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
U = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(U, "shared")); sys.path.insert(0, os.path.join(U, "..", "shared"))
from research_lib import DATA_DIR

PRE = os.path.join(DATA_DIR, "SP500_close_pre2010.parquet")


def daily_returns_long(close_post):
    """Daily simple returns 1990+: pre-2010 store up to the first panel day, panel after.
    The bad-print mask of load_panel is not applied to pre-2010 data: |r|>50 % days are
    dropped (set NaN) there instead."""
    pre = pd.read_parquet(PRE)
    r_pre = pre.pct_change(fill_method=None)
    r_pre = r_pre.where(r_pre.abs() <= 0.5)
    r_post = close_post.pct_change(fill_method=None)
    first = close_post.index[0]
    r_pre = r_pre.loc[:first - pd.Timedelta(days=1)]
    cols = close_post.columns
    return pd.concat([r_pre.reindex(columns=cols), r_post.iloc[1:]]).sort_index()


def monthly_returns(r_daily, month_end_idx):
    """Compound daily returns into periods ending at each month-end session (NaN if no data)."""
    g = np.log1p(r_daily)
    key = month_end_idx[np.searchsorted(month_end_idx, r_daily.index)] if False else None
    cnt = r_daily.notna().groupby([r_daily.index.year, r_daily.index.month]).sum()
    s = g.groupby([r_daily.index.year, r_daily.index.month]).sum(min_count=1)
    m = np.expm1(s).where(cnt >= 10)
    m.index = pd.to_datetime([f"{y}-{mo:02d}-01" for y, mo in m.index]) + pd.offsets.MonthEnd(0)
    return m


def seasonal_signal(mret, years=range(1, 21), min_years=5, kind="same"):
    """Signal for the month AFTER row t (calendar month-end index of mret).
    same:  mean of r over the same calendar month in years 1..Y back  (Heston-Sadka)
    smo:   same-month mean minus the mean of all other months over the same years (KLN 2016)
    """
    acc = None; n = None
    for y in years:
        lag = 12 * y - 1                    # row t predicts t+1; same month y years before t+1
        x = mret.shift(lag)
        acc = x.fillna(0.0) if acc is None else acc + x.fillna(0.0)
        n = x.notna().astype(float) if n is None else n + x.notna()
    same = (acc / n).where(n >= min_years)
    if kind == "same":
        return same
    Ymax = max(years)
    tot = mret.rolling(12 * Ymax, min_periods=12 * min_years).sum().shift(0)
    cnt = mret.notna().astype(float).rolling(12 * Ymax, min_periods=12 * min_years).sum()
    # other months over (t-12*Ymax, t]: total minus same-month terms
    other = (tot - acc) / (cnt - n)
    return same - other
