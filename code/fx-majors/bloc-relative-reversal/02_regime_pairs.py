"""bloc-relative-reversal -- 02 re-framing, declared after 01 (fixed blocs failed out of sample).

Instead of fixing the substitutes in advance, let the data choose them, point in time:
at each month start, for each of the 21 crosses among the 7 currencies, fit an AR(1) on
the trailing 3 years (756 rows) of the log cross level and keep the crosses whose
half-life of mean reversion is below H (estimated on past data only). Each selected cross
is traded on the z-score of its log level against its trailing L-row mean:
    position = -clip(z / 2, -1, 1)
re-set on the first row of each ISO week, crosses equal-risk, book at 5 % vol.
Grid (4 configurations): H in {60, 120} rows x L in {20, 60}.
"""
import importlib
import itertools
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
s1 = importlib.import_module("01_screen")
from fx_panel import ANN, CCYS, backtest, load_px, split_table, usd_per_ccy  # noqa: E402
from macro_data import h10_fx  # noqa: E402
from research_lib import perf_stats  # noqa: E402

PAIRS = list(itertools.combinations(CCYS, 2))


def half_life(x):
    y = x.diff().dropna().values
    xl = x.shift(1).dropna().values[-len(y):]
    xl = xl - xl.mean()
    b = (xl @ (y - y.mean())) / (xl @ xl)
    return np.inf if b >= 0 else -np.log(2) / np.log(1 + b)


def book(lvl, H, L, target=0.05, ccys=CCYS):
    lp = np.log(lvl)
    r = s1.ccy_returns(lvl)
    idx = lvl.index
    m_reb = s1.reb_rows(idx, "M")
    w_reb = s1.reb_rows(idx, "W")
    pairs = [p for p in PAIRS if p[0] in ccys and p[1] in ccys]
    sel = pd.DataFrame(False, index=idx, columns=[f"{a}{b}" for a, b in pairs])
    for i in np.where(m_reb)[0]:
        if i < 756:
            continue
        for a, b in pairs:
            x = (lp[a] - lp[b]).iloc[i - 756:i + 1].dropna()
            if len(x) > 600 and half_life(x) < H:
                sel.iloc[i, sel.columns.get_loc(f"{a}{b}")] = True
    sel = sel.where(np.repeat(m_reb[:, None], sel.shape[1], axis=1)).ffill().fillna(False).astype(bool)
    parts = []
    for a, b in pairs:
        x = lp[a] - lp[b]
        z = (x - x.rolling(L).mean()) / x.rolling(L).std()
        pos = (-(z / 2).clip(-1, 1)).where(sel[f"{a}{b}"], 0.0).fillna(0.0)
        W = pd.DataFrame(0.0, index=idx, columns=CCYS)
        W[a] = pos
        W[b] = -pos
        parts.append(s1.scale_hold(W, r, w_reb, target / np.sqrt(len(pairs))))
    W = sum(parts)
    return s1.scale_hold(W, r, w_reb, target), sel


def main():
    px = load_px()
    lvl = usd_per_ccy(px)
    h = h10_fx().loc["1984-01":"2009-12-31"].dropna(how="all").ffill()
    rows = []
    for H in (60, 120):
        for L in (20, 60):
            W, sel = book(lvl, H, L)
            net, _, _, st = backtest(W, px, cost=None)
            t = split_table(net)
            Wa, sa = book(h.loc[:"1998-12-31"], H, L, ccys=[c for c in CCYS if c != "EUR"])
            Wb, sb = book(h.loc["1998-01-01":], H, L)
            na = s1.h10_net(Wa, h.loc[:"1998-12-31"]).loc["1987":]
            nb = s1.h10_net(Wb, h.loc["1998-01-01":]).loc["2001":]
            rows.append({"H": H, "L": L, "full": t.loc["FULL", "Sharpe"], "IS": t.loc["IS", "Sharpe"],
                         "OOS": t.loc["OOS", "Sharpe"], "MaxDD": st["MaxDD"], "Turn": st["Turnover_ann"],
                         "Cost_bp": st["CostDrag_bp"], "avg_sel": sel.sum(axis=1).loc["2013":].mean(),
                         "H10_87_98": perf_stats(na, ann=ANN)["Sharpe"],
                         "H10_01_09": perf_stats(nb, ann=ANN)["Sharpe"]})
            print(rows[-1], flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(HERE, "02_regime_pairs.csv"), index=False)
    print(out.round(2).to_string())


if __name__ == "__main__":
    main()
