"""return-seasonality -- deployable target weights (earnings-month seasonal composite).

    import sys; sys.path.insert(0, "code/us-large-cap/shared")
    from modload import load
    S = load("code/us-large-cap/return-seasonality/strategy.py")
    X = S.panel_inputs()                 # close/member/sector (panel), pre-2010 closes, earnings dates
    W = S.seasonal_weights(X)            # DataFrame (dates x tickers) of target weights

Signal, per S&P 500 member i at the close of the last NYSE session of month t (for month t+1):
    smo(a..b) = mean return of i in calendar month (t+1) over the years a..b back
                minus i's mean return over all other months of those years
                (Keloharju-Linnainmaa-Nyberg 2016 "same-month minus other-month")
    score = z(smo over years 6..20) - z(smo over years 1..5)     # sector-demeaned z-scores
The long-lag seasonal premium persists; the short-lag same-month return reverses (sign set on
2011-2017 only). Both live in **expected earnings months**: only names that announced earnings in
calendar month t+1 one year earlier (known in advance) enter the book.
Book: linear dollar-neutral weights on the score within that set, gross 1, set at the month-end
close and held to the next month-end. No beta hedge (beta-hedging changed nothing, report §4).

Monthly returns before 2010 come from data/SP500_close_pre2010.parquet (fetch_pre2010.py),
chained to the daily cache on returns. Timing: weights at close t earn t -> t+1; fills at the
close the signal was computed on; research costs 5 bp per side on sum |dw|.
"""
import os, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
U = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(U, "shared")); sys.path.insert(0, os.path.join(U, "..", "shared"))
from research_lib import DATA_DIR
from trading_calendar import month_end_sessions

PRE = os.path.join(DATA_DIR, "SP500_close_pre2010.parquet")
EARN = os.path.join(DATA_DIR, "SP500_earnings_dates.parquet")


def panel_inputs(start="2010-01-01"):
    from panel import load_panel
    sys.path.insert(0, os.path.join(U, "quality-value-composite"))
    from common import sector_map
    P = load_panel(start=start)
    E = pd.read_parquet(EARN)[["ticker", "date"]]
    return {"close": P["close"], "member": P["member"], "sector": sector_map(P),
            "pre_close": pd.read_parquet(PRE), "earnings": E}


def _monthly(close, pre_close):
    r_pre = pre_close.pct_change(fill_method=None)
    r_pre = r_pre.where(r_pre.abs() <= 0.5)
    r_post = close.pct_change(fill_method=None)
    r_pre = r_pre.loc[:close.index[0] - pd.Timedelta(days=1)].reindex(columns=close.columns)
    r = pd.concat([r_pre, r_post.iloc[1:]]).sort_index()
    g = np.log1p(r)
    key = [r.index.year, r.index.month]
    cnt = r.notna().groupby(key).sum()
    m = np.expm1(g.groupby(key).sum(min_count=1)).where(cnt >= 10)
    m.index = pd.to_datetime([f"{y}-{mo:02d}-01" for y, mo in m.index]) + pd.offsets.MonthEnd(0)
    return m


def _smo(mret, a, b, min_years=5):
    acc = n = None
    for y in range(a, b + 1):
        x = mret.shift(12 * y - 1)
        acc = x.fillna(0.0) if acc is None else acc + x.fillna(0.0)
        n = x.notna().astype(float) if n is None else n + x.notna()
    same = acc / n
    tot = mret.rolling(12 * b, min_periods=12 * min(min_years, b - a + 1)).sum()
    cnt = mret.notna().astype(float).rolling(12 * b, min_periods=12 * min(min_years, b - a + 1)).sum()
    out = same - (tot - acc) / (cnt - n)
    return out.where(n >= min(min_years, b - a + 1))


def _sector_z(sig, sector, mask, clip=3.0):
    s = sig.where(mask)
    z = s.sub(s.mean(axis=1), axis=0).div(s.std(axis=1, ddof=1), axis=0).clip(-clip, clip)
    out = z.copy()
    sec = sector.reindex(z.columns).fillna("UNK")
    for _, cols in sec.groupby(sec).groups.items():
        cols = list(cols)
        out[cols] = z[cols].sub(z[cols].mean(axis=1), axis=0)
    return out


def seasonal_weights(X, short=(1, 5), long=(6, 20), w_short=1.0, earnings_only=True, start="2011-01-01"):
    close, sector = X["close"], X["sector"]
    member = X["member"].fillna(False).astype(bool)
    dates = close.index
    me = month_end_sessions(dates)
    cal = me + pd.offsets.MonthEnd(0)
    mret = _monthly(close, X["pre_close"])

    def at_me(df):
        out = df.reindex(cal)
        out.index = me
        return out

    s_short = at_me(_smo(mret, *short)).reindex(columns=close.columns)
    s_long = at_me(_smo(mret, *long)).reindex(columns=close.columns)
    mem = member.reindex(me).fillna(False)
    mask = mem & (s_short.notna() | s_long.notna())
    if earnings_only:
        E = X["earnings"].copy()
        E["m"] = pd.to_datetime(E["date"]) + pd.offsets.MonthEnd(0)
        E = E[E["m"] <= cal[-1]]                     # only announcements already in the past matter
        ann = pd.crosstab(E["m"], E["ticker"]).gt(0)
        ann = ann.reindex(pd.date_range(cal[0] - pd.DateOffset(months=13), cal[-1], freq="ME"), fill_value=False)
        ann = ann.reindex(columns=close.columns, fill_value=False)
        exp_next = at_me(ann.shift(11).fillna(False).astype(bool)).fillna(False).astype(bool)
        mask = mask & exp_next
    z1 = _sector_z(s_short, sector, mask)
    z6 = _sector_z(s_long, sector, mask)
    score = (z6.fillna(0.0) - w_short * z1.fillna(0.0)).where(mask)
    score = score.sub(score.mean(axis=1), axis=0)
    w = score.div(score.abs().sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    w = w.reindex(dates).ffill().fillna(0.0)
    return w.loc[start:] if start else w


if __name__ == "__main__":
    from xs_lib import xs_backtest
    X = panel_inputs()
    W = seasonal_weights(X)
    ret = X["close"].pct_change(fill_method=None).loc[W.index[0]:]
    net, st = xs_backtest(W, ret, cost_bps=5.0)
    sh = lambda x: x.mean() / x.std() * np.sqrt(252)
    print("full %.3f IS %.3f OOS %.3f  turn %.1f  names %.0f" % (sh(net), sh(net.loc[:"2017"]), sh(net.loc["2018":]),
          st["Turnover_ann"], st["AvgNames"]))
    print("latest:", W.index[-1].date(), "gross %.2f names %d" % (W.iloc[-1].abs().sum(), (W.iloc[-1] != 0).sum()))
