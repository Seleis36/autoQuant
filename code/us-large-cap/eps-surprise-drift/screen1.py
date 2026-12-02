"""Tradeable books on the consensus surprise, PIT thresholds (percentile of the event's surprise
among all prints in the trailing 252 sessions before its reaction bar).
(a) monthly: at each month-end, names with a reaction bar in the last H sessions; score = PIT
    percentile - 0.5; sector-neutral linear book over those names; others 0.
(b) event: from the reaction-bar close, long if percentile >= 0.7, short if <= 0.3, 1 % of capital
    per event, sector-hedged, hold K bars."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from event_study import *
from trading_calendar import month_end_sessions
from common import splits_row
from xs_lib import xs_backtest

P = load_panel(); close, member = P["close"], P["member"]; sector = sector_map(P)
ret = close.pct_change(fill_method=None); sess = close.index
E = pd.read_parquet(os.path.join(HERE, "events.parquet"))
E = E.sort_values("rpos").reset_index(drop=True)
def pit_pct(col):
    v = E[col].values; p = E.rpos.values; out = np.full(len(E), np.nan)
    for i in range(len(E)):
        lo = np.searchsorted(p, p[i] - 252, side="left"); hi = np.searchsorted(p, p[i], side="left")
        ref = v[lo:hi]; ref = ref[~np.isnan(ref)]
        if len(ref) >= 500 and not np.isnan(v[i]):
            out[i] = (ref < v[i]).mean()
    return out
for m in ["px", "dm", "pct"]:
    E[f"pp_{m}"] = pit_pct(m)
sec = sector.reindex(close.columns).fillna("UNK")
secw = {}
for s_, cols in sec.groupby(sec).groups.items():
    mm = member[list(cols)].astype(float); secw[s_] = (list(cols), mm.div(mm.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0))
def sector_hedge(W):
    H = pd.DataFrame(0.0, index=W.index, columns=W.columns)
    for s_, (cols, sw) in secw.items():
        H[cols] = -sw.mul(W[cols].sum(axis=1), axis=0)
    return W + H
me = month_end_sessions(sess)
rows = []
for m in ["px", "dm", "pct"]:
    # (a) monthly
    for Hh in [42, 63]:
        S = pd.DataFrame(np.nan, index=me, columns=close.columns)
        ev = E.dropna(subset=[f"pp_{m}"])
        mpos = sess.get_indexer(me)
        for t, mp in zip(me, mpos):
            sel = ev[(ev.rpos <= mp) & (ev.rpos > mp - Hh)]
            sel = sel.drop_duplicates("ticker", keep="last")
            S.loc[t, sel.ticker.values] = sel[f"pp_{m}"].values - 0.5
        mask = member.reindex(me).fillna(False) & S.notna()
        z = S.where(mask)
        for s_, (cols, _) in secw.items():
            z[cols] = z[cols].sub(z[cols].mean(axis=1), axis=0)
        w = z.div(z.abs().sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
        wd = w.reindex(sess).ffill().fillna(0.0).loc["2011-01-01":]
        net, st = xs_backtest(wd, ret.loc["2011-01-01":], cost_bps=5.0); r = splits_row(net, st)
        r.update({"book": f"monthly_{m}_H{Hh}", "names": st["AvgNames"]}); rows.append(r)
        net.to_frame().to_parquet(os.path.join(HERE, f"nets_s1_monthly_{m}_H{Hh}.parquet"))
    # (b) event
    for K in [21, 42]:
        W = pd.DataFrame(0.0, index=sess, columns=close.columns)
        ev = E.dropna(subset=[f"pp_{m}"])
        for pp, p0, t in zip(ev[f"pp_{m}"].values, ev.rpos.values, ev.ticker.values):
            sgn = 1.0 if pp >= 0.7 else (-1.0 if pp <= 0.3 else 0.0)
            if sgn != 0:
                W.iloc[p0:p0 + K, W.columns.get_loc(t)] += 0.01 * sgn
        W = sector_hedge(W.where(member, 0.0))
        net, st = xs_backtest(W.loc["2011-01-01":], ret.loc["2011-01-01":], cost_bps=5.0); r = splits_row(net, st)
        r.update({"book": f"event_{m}_K{K}", "names": st["AvgNames"], "avg_gross": st["AvgGross"]}); rows.append(r)
        net.to_frame().to_parquet(os.path.join(HERE, f"nets_s1_event_{m}_K{K}.parquet"))
out = pd.DataFrame(rows).set_index("book").round(3)
pd.set_option("display.width", 250)
print(out.to_string())
out.to_csv(os.path.join(HERE, "screen1_results.csv"))
