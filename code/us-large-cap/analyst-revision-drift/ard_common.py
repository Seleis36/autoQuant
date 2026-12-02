"""Shared helpers for analyst-revision-drift research (not the deployable strategy)."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
U = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(U, "shared")); sys.path.insert(0, os.path.join(U, "..", "shared"))
from research_lib import DATA_DIR

ACTIONS = os.path.join(DATA_DIR, "SP500_analyst_actions.parquet")


def load_actions(tz_src="UTC", cutoff_et="15:30"):
    """Actions with `day`: the first trading session whose CLOSE comes after the action is public.
    An action stamped before `cutoff_et` (ET) on a weekday is tradeable at that day's close."""
    d = pd.read_parquet(ACTIONS)
    ts = pd.to_datetime(d["ts"]).dt.tz_localize(tz_src).dt.tz_convert("America/New_York").dt.tz_localize(None)
    d["ts_et"] = ts
    hh = ts.dt.hour + ts.dt.minute / 60
    h, m = map(int, cutoff_et.split(":"))
    late = hh >= h + m / 60
    d["cal_day"] = ts.dt.normalize() + pd.to_timedelta(late.astype(int), unit="D")
    d["pt_action"] = d["pt_action"].str.capitalize()
    return d


def to_session(cal_day, sessions):
    """Map calendar days to the first session >= that day."""
    sessions = pd.DatetimeIndex(sessions)
    pos = sessions.searchsorted(pd.DatetimeIndex(cal_day), side="left")
    pos = np.clip(pos, 0, len(sessions) - 1)
    out = sessions[pos]
    valid = pd.DatetimeIndex(cal_day) <= sessions[-1]
    return pd.Series(np.where(valid, out, pd.NaT), index=getattr(cal_day, "index", None))


def sector_resid(ret, member, sector):
    """Sector-demeaned simple daily returns over members."""
    r = ret.where(member)
    out = r.copy()
    sec = sector.reindex(r.columns).fillna("UNK")
    for _, cols in sec.groupby(sec).groups.items():
        cols = list(cols)
        out[cols] = r[cols].sub(r[cols].mean(axis=1), axis=0)
    return out

ACTIONS_CORP = os.path.join(DATA_DIR, "SP500_actions.parquet")
BUY = {"buy", "outperform", "overweight", "strong buy", "positive", "accumulate", "add", "sector outperform",
       "market outperform", "top pick", "conviction buy", "long-term buy", "sector overweight", "speculative buy",
       "outperformer", "above average", "moderate buy", "trading buy", "buy/positive"}
SELL = {"sell", "underperform", "underweight", "strong sell", "reduce", "negative", "sector underperform",
        "market underperform", "sector underweight", "underperformer", "below average", "moderate sell"}


def grade_score(g):
    g = g.fillna("").str.lower().str.strip()
    return np.where(g.isin(BUY), 1.0, np.where(g.isin(SELL), -1.0, np.where(g == "", np.nan, 0.0)))


def split_after(dates, tickers):
    """Wide product of split ratios with ex-date strictly after d."""
    a = pd.read_parquet(ACTIONS_CORP)
    dates = pd.DatetimeIndex(dates)
    out = pd.DataFrame(1.0, index=dates, columns=pd.Index(tickers))
    sp = a[(a.split > 0) & a.ticker.isin(tickers)]
    for t, g in sp.groupby("ticker"):
        f = np.ones(len(dates))
        for dt, ratio in zip(g.date, g.split):
            f[dates < dt] *= ratio
        out[t] = f
    return out


def div_factor(adj_close):
    """Yahoo dividend adjustment factor F (adj = split-adj raw x F), rebuilt from ex-dates."""
    a = pd.read_parquet(ACTIONS_CORP)
    F = pd.DataFrame(1.0, index=adj_close.index, columns=adj_close.columns)
    dv = a[(a.dividend > 0) & a.ticker.isin(adj_close.columns)]
    idx = adj_close.index
    for t, g in dv.groupby("ticker"):
        px = adj_close[t]; f = np.ones(len(idx)); cur = 1.0
        for dt, D in sorted(zip(g.date, g.dividend), reverse=True):
            k = idx.searchsorted(dt)
            if k <= 0 or k >= len(idx):
                continue
            p_prev = px.iloc[k - 1]
            if not np.isfinite(p_prev):
                continue
            C = p_prev / cur + D
            cur = cur * (C - D) / C
            f[:k] = cur
        F[t] = f
    return F
