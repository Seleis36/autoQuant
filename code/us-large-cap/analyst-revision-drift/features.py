"""Month-end analyst-consensus state per ticker, built only from actions public by the close.

Saves feats_<name>.parquet (wide, month-end sessions x tickers) in this folder."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ard_common import *
from panel import load_panel
from trading_calendar import month_end_sessions


def build(close, dates, d=None, rating_age=365, pt_age=180, rev_win=63):
    """close: adjusted close (wide). dates: evaluation sessions (e.g. month-ends).
    Returns dict of wide frames indexed by `dates`."""
    sess = close.index
    tix = list(close.columns)
    if d is None:
        d = load_actions()
    d = d[d.ticker.isin(tix)].copy()
    d["day"] = pd.DatetimeIndex(to_session(d["cal_day"], sess).values).astype("datetime64[ns]")
    d = d.dropna(subset=["day"])
    d["score"] = grade_score(d["to_grade"])
    d["lr"] = np.log(d.pt / d.pt_prior).where((d.pt > 0) & (d.pt_prior > 0))
    d.loc[d.lr.abs() > 1.0, "lr"] = np.nan       # split / data errors
    d["pt"] = d.pt.where(d.pt > 0)
    d = d.sort_values("day")
    # raw price: adj / F * S_after
    S = split_after(sess, tix); F = div_factor(close)
    raw = close / F * S
    S_at = S  # PT issued at day a is on raw basis of a; on date t its split-adjusted-to-t value = pt * S(t)/S(a)
    # per (ticker, firm) latest state at each date via merge_asof
    grid = pd.DataFrame({"date": pd.DatetimeIndex(dates).astype("datetime64[ns]")})
    out = {k: pd.DataFrame(np.nan, index=pd.DatetimeIndex(dates), columns=tix) for k in
           ["n_rate", "score", "buy_frac", "sell_frac", "n_pt", "upside", "pt_disp", "net_rev", "pt_rev", "n_act", "pt_rev_n"]}
    s_idx = {t: i for i, t in enumerate(tix)}
    Sv = S.values; sp = {dt: i for i, dt in enumerate(sess)}
    rawd = raw.reindex(pd.DatetimeIndex(dates))
    for t, g in d.groupby("ticker"):
        ci = s_idx[t]
        g = g.copy()
        g["S_a"] = Sv[[sp[x] for x in g.day], ci]
        # latest action per firm as of each date
        rows = []
        for firm, gf in g.groupby("firm"):
            # rating: last action with a known score
            gr = gf.dropna(subset=["score"])[["day", "score"]].rename(columns={"day": "rday"})
            gp = gf.dropna(subset=["pt"])[["day", "pt", "S_a"]].rename(columns={"day": "pday"})
            m = grid.copy()
            if len(gr):
                m = pd.merge_asof(m, gr.sort_values("rday"), left_on="date", right_on="rday", direction="backward")
            else:
                m["rday"] = pd.NaT; m["score"] = np.nan
            if len(gp):
                m = pd.merge_asof(m, gp.sort_values("pday"), left_on="date", right_on="pday", direction="backward")
            else:
                m["pday"] = pd.NaT; m["pt"] = np.nan; m["S_a"] = np.nan
            m["firm"] = firm
            rows.append(m)
        M = pd.concat(rows)
        M.loc[(M.date - M.rday).dt.days > rating_age, "score"] = np.nan
        M.loc[(M.date - M.pday).dt.days > pt_age, "pt"] = np.nan
        St = pd.Series(Sv[[sp[x] for x in M.date], ci], index=M.index)
        M["pt_t"] = M.pt * St / M.S_a           # convert to date-t raw basis (split after issue)
        G = M.groupby("date")
        out["n_rate"][t] = G.score.count()
        out["score"][t] = G.score.mean()
        out["buy_frac"][t] = G.score.apply(lambda x: (x == 1).sum() / max(x.notna().sum(), 1))
        out["sell_frac"][t] = G.score.apply(lambda x: (x == -1).sum() / max(x.notna().sum(), 1))
        out["n_pt"][t] = G.pt_t.count()
        med = G.pt_t.median()
        out["upside"][t] = med / rawd[t] - 1
        out["pt_disp"][t] = G.pt_t.apply(lambda x: np.log(x.dropna()).std() if x.notna().sum() >= 3 else np.nan)
        # flows over (t-rev_win, t]
        dd = pd.DatetimeIndex(dates)
        pos_t = sess.searchsorted(dd)
        start = sess[np.clip(pos_t - rev_win + 1, 0, len(sess) - 1)]
        day = g.day.values
        cs_up = np.r_[0, np.cumsum((g.action == "up").values)]
        cs_dn = np.r_[0, np.cumsum((g.action == "down").values)]
        lrv = g.lr.fillna(0.0).values; lrn = g.lr.notna().values.astype(float)
        cs_lr = np.r_[0, np.cumsum(lrv)]; cs_n = np.r_[0, np.cumsum(lrn)]
        cs_all = np.arange(len(g) + 1)
        hi = np.searchsorted(day, dd.values, side="right"); lo = np.searchsorted(day, start.values, side="left")
        nr = out["n_rate"][t].values
        out["net_rev"][t] = (cs_up[hi] - cs_up[lo] - (cs_dn[hi] - cs_dn[lo])) / np.maximum(nr, 1)
        n = cs_n[hi] - cs_n[lo]
        out["pt_rev"][t] = np.where(n > 0, (cs_lr[hi] - cs_lr[lo]) / np.maximum(n, 1), np.nan)
        out["pt_rev_n"][t] = n
        out["n_act"][t] = cs_all[hi] - cs_all[lo]
    return out


if __name__ == "__main__":
    P = load_panel()
    close = P["close"]
    me = month_end_sessions(close.index)
    me = me[me >= "2012-06-01"]
    out = build(close, me)
    for k, v in out.items():
        v.to_parquet(os.path.join(HERE, f"feats_{k}.parquet"))
        print(k, v.notna().sum(axis=1).iloc[[0, 12, 60, -1]].tolist())
