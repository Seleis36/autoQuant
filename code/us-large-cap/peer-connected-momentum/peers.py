"""Correlation peers at each month-end: top-K members by correlation of daily market-residual
returns over the trailing `win` sessions (>= 80 % coverage). Saves peers_<K>_<scope>.pkl:
{month_end: {ticker: [peer tickers]}} for scope in {all, xsec (other sectors only)}."""
import os, sys, pickle
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); U = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(U, "shared")); sys.path.insert(0, os.path.join(U, "..", "shared"))
sys.path.insert(0, os.path.join(U, "quality-value-composite"))
from panel import load_panel
from trading_calendar import month_end_sessions
from common import sector_map


def build(close, member, sector, dates, win=504, K=(10, 25)):
    ret = close.pct_change(fill_method=None)
    M = ret.where(member).mean(axis=1)
    sec = np.asarray(sector.reindex(close.columns).fillna("UNK").astype(object).values)
    out = {(k, s): {} for k in K for s in ["all", "xsec"]}
    pos_all = close.index
    for t in dates:
        p = pos_all.get_loc(t)
        if p < win: continue
        R = ret.iloc[p - win + 1:p + 1]; m = M.iloc[p - win + 1:p + 1]
        mem = member.iloc[p].values
        ok = mem & (R.notna().mean().values >= 0.8)
        cols = np.where(ok)[0]
        X = R.iloc[:, cols]
        b = X.apply(lambda s: s.cov(m) / m.var())
        E = X.sub(np.outer(m.values, b.values) * 0 + m.values[:, None] * b.values[None, :], axis=None) if False else X - m.values[:, None] * b.values[None, :]
        E = E.fillna(0.0).values
        E = (E - E.mean(0)) / (E.std(0) + 1e-12)
        C = (E.T @ E) / len(E)
        np.fill_diagonal(C, -np.inf)
        names = close.columns[cols]; secs = sec[cols]
        for scope in ["all", "xsec"]:
            Cs = C.copy()
            if scope == "xsec":
                Cs[secs[:, None] == secs[None, :]] = -np.inf
            order = np.argsort(-Cs, axis=1)
            for k in K:
                out[(k, scope)][t] = {names[i]: list(names[order[i, :k]]) for i in range(len(names))}
    return out


if __name__ == "__main__":
    P = load_panel(); sector = sector_map(P)
    me = month_end_sessions(P["close"].index)
    me = me[me >= "2011-12-01"]
    out = build(P["close"], P["member"], sector, me)
    for (k, s), v in out.items():
        pickle.dump(v, open(os.path.join(HERE, f"peers_{k}_{s}.pkl"), "wb"))
        print(k, s, len(v))
