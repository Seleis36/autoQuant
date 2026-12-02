"""Screen 2 (re-framings): (a) weekly lead-lag: peers' past-5-session return (and minus own)
vs next-5-session sector-residual return, 5 overlapping daily tranches; (b) peers' 3-month
return; (c) tight-peer subset (mean peer correlation above the cross-sectional median)."""
import os, sys, pickle
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "screen1.py")).read().split("PE = {")[0])
from xs_lib import smooth_weights
pe = pickle.load(open(os.path.join(HERE, "peers_10_all.pkl"), "rb"))
me = pd.DatetimeIndex(sorted(pe.keys()))
sec = sector.reindex(close.columns).fillna("UNK")
def resid_fwd(fwd, mask):
    f = fwd.where(mask)
    for _, cols in sec.groupby(sec).groups.items():
        cols = list(cols); f[cols] = f[cols].sub(f[cols].mean(axis=1), axis=0)
    return f
# daily peer membership: carry the month-end peer sets forward (PIT)
tick_idx = {t: i for i, t in enumerate(close.columns)}
dates = close.index[close.index >= me[0]]
r5 = close / close.shift(5) - 1
r63 = close / close.shift(63) - 1
A = np.full((len(close.columns), len(close.columns)), 0.0)
rows = []
def daily_peer_signal(sig):
    out = pd.DataFrame(np.nan, index=dates, columns=close.columns)
    cur = None; me_set = set(me)
    sv = sig.reindex(dates).values
    for i, t in enumerate(dates):
        if t in me_set:
            d = pe[t]; G = np.zeros((len(close.columns), len(close.columns)))
            for a, v in d.items():
                G[tick_idx[a], [tick_idx[x] for x in v]] = 1.0 / len(v)
            cur = G; have = np.array([c in d for c in close.columns])
        x = np.nan_to_num(sv[i]); val = np.where(~np.isnan(sv[i]), 1.0, 0.0)
        num = cur @ x; den = cur @ val
        out.iloc[i] = np.where(have & (den > 0.5), num / np.maximum(den, 1e-9), np.nan)
    return out
p5 = daily_peer_signal(r5)
fwd5 = close.shift(-5) / close - 1
memd = member.reindex(dates).fillna(False)
for k, s in {"peer_5d": p5, "peer_m_own_5d": p5 - r5.reindex(dates)}.items():
    mask = memd & s.notna()
    z = sector_z(s, sector, mask)
    ic = ic_series(z.iloc[::5], resid_fwd(fwd5.reindex(dates), memd).iloc[::5], mask.iloc[::5]).dropna()
    w = book_weights(z, mask & z.notna(), kind="linear")
    w = smooth_weights(w, 5)
    net, st = xs_backtest(w, ret.loc[dates[0]:], cost_bps=5.0); r = splits_row(net, st)
    rows.append({"sig": k, "IC": ic.mean(), "IC_t": ic.mean() / ic.std() * np.sqrt(len(ic)), "IC_IS": ic.loc[:"2017"].mean(), "IC_OOS": ic.loc["2018":].mean(),
                 "gross": r["gross"], "Sh_full": r["FULL"], "Sh_IS": r["IS"], "Sh_OOS": r["OOS"], "turn": r["turn"]})
# monthly: 3-month peer return, tight-peer subset
mem_me = member.reindex(me).fillna(False)
c_me = close.reindex(me); fwd = c_me.shift(-1) / c_me - 1
fr = resid_fwd(fwd, mem_me)
p63 = peer_avg(r63, pe); p21 = peer_avg(r1, pe)
# tightness: mean correlation of the 10 peers is not stored -> proxy with peer-return dispersion fit:
# realised 252d correlation between own daily return and the peer basket at month-end
pdaily = daily_peer_signal(ret)
tight = ret.reindex(dates).rolling(252, min_periods=200).corr(pdaily).reindex(me)
cases = {"peer_3m": (p63, None), "peer_m_own_3m": (p63 - r63.reindex(me), None),
         "peer_1m_tight": (p21, tight), "peer_m_own_1m_tight": (p21 - r1.reindex(me), tight)}
for k, (s, tt) in cases.items():
    mask = mem_me & s.notna()
    if tt is not None:
        mask = mask & tt.gt(tt.where(mask).median(axis=1), axis=0)
    z = sector_z(s, sector, mask)
    ic = ic_series(z, fr, mask).dropna()
    w = book_weights(z, mask & z.notna(), kind="linear")
    wd = w.reindex(close.index).ffill().fillna(0.0).loc[me[0]:]
    net, st = xs_backtest(wd, ret.loc[me[0]:], cost_bps=5.0); r = splits_row(net, st)
    rows.append({"sig": k, "IC": ic.mean(), "IC_t": ic.mean() / ic.std() * np.sqrt(len(ic)), "IC_IS": ic.loc[:"2017"].mean(), "IC_OOS": ic.loc["2018":].mean(),
                 "gross": r["gross"], "Sh_full": r["FULL"], "Sh_IS": r["IS"], "Sh_OOS": r["OOS"], "turn": r["turn"]})
out = pd.DataFrame(rows).round(3)
pd.set_option("display.width", 250)
print(out.to_string())
out.to_csv(os.path.join(HERE, "screen2_results.csv"), index=False)
