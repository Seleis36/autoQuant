"""ETH around scheduled US macro releases (FOMC 14:00 ET, CPI and payrolls 08:30 ET).

Port of spot-btc/macro-event-premium with the calendar imported unchanged (events.py there:
ALFRED vintage dates = release dates, scheduled FOMC list). Pre-registered from the BTC study:
the pre-release windows [T-1h, T), [T-3h, T), [T-6h, T) are the hypothesis; the post windows are
descriptive. Placebo: the same UTC window on the same weekday +-1 and +-2 weeks (non-event days).
Split: the spot-eth standing one, IS <= 2023 / OOS 2024+.
Price at t = close of the 1m bar ending at t (Binance ETHUSDT and BTCUSDT)."""
import importlib.util
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "code", "shared"))
from bars import load_bars  # noqa: E402

_spec = importlib.util.spec_from_file_location("btc_events", os.path.join(REPO, "code", "spot-btc", "macro-event-premium", "events.py"))
events = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(events)
SPLITS = {"IS": ("2017-09-01", "2023-12-31 23:59"), "OOS": ("2024-01-01", "2100-01-01")}
WINS = [(-24, 0), (-6, 0), (-3, 0), (-1, 0), (0, 1), (0, 3), (0, 24)]


def price_grid(sym="ETHUSDT"):
    m = load_bars(sym, "1m")["Close"]
    px = pd.Series(m.values, index=m.index + pd.Timedelta(minutes=1))
    grid = pd.date_range(px.index[0].ceil("30min"), px.index[-1], freq="30min")
    return np.log(px.reindex(px.index.union(grid)).ffill().reindex(grid))


def win_ret(logp, times, a, b):
    return logp.reindex(times + pd.Timedelta(hours=b)).values - logp.reindex(times + pd.Timedelta(hours=a)).values


def event_table(logp, ev):
    evset = set(ev.t.dt.normalize())
    rows = []
    for (a, b) in WINS:
        r_ev = win_ret(logp, ev.t, a, b)
        pl = []
        for k in (-14, -7, 7, 14):
            tt = ev.t + pd.Timedelta(days=k)
            v = win_ret(logp, tt, a, b)
            v[tt.dt.normalize().isin(evset).values] = np.nan
            pl.append(v)
        pl = np.nanmean(np.vstack(pl), axis=0)
        e = ev.assign(ev=r_ev, pl=pl)
        for half, (lo, hi) in SPLITS.items():
            for kind in ["ALL", "FOMC", "CPI", "NFP"]:
                s = e[(e.t >= lo) & (e.t <= hi)]
                if kind != "ALL":
                    s = s[s.kind == kind]
                d = (s.ev - s.pl).dropna()
                rows.append({"win": f"[{a},{b})", "half": half, "kind": kind, "n": len(d),
                             "event_bp": s.ev.mean() * 1e4, "diff_bp": d.mean() * 1e4,
                             "t_diff": d.mean() / d.std() * np.sqrt(len(d))})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    ev = events.event_times("2017-09-01")
    for sym in ("ETHUSDT", "BTCUSDT"):
        logp = price_grid(sym)
        e = ev[(ev.t > logp.index[0] + pd.Timedelta(days=20)) & (ev.t < logp.index[-1] - pd.Timedelta(days=20))]
        res = event_table(logp, e)
        res.to_csv(os.path.join(HERE, f"exp01_{sym}.csv"), index=False)
        print(f"\n=== {sym}: event minus clock-time placebo (bp, t), {len(e)} events ===")
        print(res.pivot_table(index=["win", "kind"], columns="half", values=["event_bp", "diff_bp", "t_diff"],
                              sort=False).round(1).to_string())
