"""bloc-relative-reversal -- 01 screen. Hypotheses and variants fixed before the first run.

Idea. Currencies of economies with similar fundamentals (commodity exporters; the
European neighbours) are close substitutes for reserve managers, real-money and
macro funds, and are tied by trade and policy. An idiosyncratic shock to one of them
pushes it away from the bloc; part of that displacement is flow-driven and reverts over
months. Bet on the relative reversal INSIDE each bloc, never on the bloc vs the dollar,
so the dollar, risk-on/off and commodity factors are hedged by construction.

Prior evidence and what is out of sample. `terms-of-trade-fx` (2026-09-26) found a 6m
AUD/CAD/NZD relative reversal post hoc (0.66 on `=X`, 0.32 on H.10 2000-26). So the
commodity bloc on 2000-2026 is NOT a fresh test. Fresh: the European bloc (EUR/GBP/CHF)
everywhere, and both blocs on H.10 1986-1999.

Blocs (fixed): COM = AUD CAD NZD; EUR = EUR GBP CHF (H.10 before 1999: GBP CHF only).
JPY has no substitute in G10 and is left out. Signal: -(log spot change over k months)
demeaned within the bloc, sum|w| = 1 per bloc; the bloc books are scaled to equal
ex-ante vol and the sum is scaled to 5 % (EWMA, re-set at each rebalance).
Grid: bloc {COM, EUR, BOTH} x k {3, 6, 12, combo = mean of the three z-scores} x
rebalance {M = first row of the month, W = first row of the ISO week}.  Primary: BOTH,
k = 6, M.  24 configurations.
Samples: `=X` 2010-26 at the measured 00:00 UTC half-spread (IS 2010-19 / OOS 2020-26);
Fed H.10 noon rates 1986-1999 and 2000-2009 at 1 bp/side.
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "shared"))
from fx_panel import ANN, CCYS, backtest, load_px, split_table, usd_per_ccy  # noqa: E402
from macro_data import h10_fx  # noqa: E402
from research_lib import perf_stats  # noqa: E402

BLOCS = {"COM": ["AUD", "CAD", "NZD"], "EUR": ["EUR", "GBP", "CHF"]}
KS = {3: 63, 6: 126, 12: 252}


def reb_rows(idx, freq):
    s = pd.Series(idx, index=idx)
    key = idx.to_period("M") if freq == "M" else idx.to_period("W-SUN")
    return s.groupby(key).transform("min").eq(s).values


def bloc_signal(lp, members, k):
    m = [c for c in members if c in lp.columns and lp[c].notna().any()]
    if k == "combo":
        zs = []
        for kk in KS.values():
            ch = lp[m] - lp[m].shift(kk)
            d = ch.sub(ch.mean(axis=1), axis=0)
            zs.append(d.div(d.abs().sum(axis=1), axis=0))
        d = sum(zs) / len(zs)
    else:
        ch = lp[m] - lp[m].shift(KS[k])
        d = ch.sub(ch.mean(axis=1), axis=0)
    w = -d.div(d.abs().sum(axis=1).replace(0, np.nan), axis=0)
    return w.reindex(columns=CCYS).fillna(0.0)


def ccy_returns(lvl):
    return lvl.pct_change(fill_method=None).fillna(0.0)


def scale_hold(W, r, reb, target, halflife=60):
    """Hold W from each rebalance row; scale to `target` vol using the EWMA of the unit
    book's own past daily return, re-set at the rebalance only."""
    W = W.where(np.repeat(reb[:, None], W.shape[1], axis=1)).ffill().fillna(0.0)
    g = (W.shift(1).fillna(0.0) * r).sum(axis=1)
    v = g.ewm(halflife=halflife, min_periods=40).std() * np.sqrt(ANN)
    k = (target / v).clip(upper=4.0).where(reb).ffill().fillna(0.0)
    return W.mul(k, axis=0)


def book(lvl, bloc, k, freq, target=0.05, drop=()):
    r = ccy_returns(lvl)
    lp = np.log(lvl)
    reb = reb_rows(lvl.index, freq)
    blocs = list(BLOCS) if bloc == "BOTH" else [bloc]
    parts = []
    for b in blocs:
        mem = [c for c in BLOCS[b] if c not in drop]
        if len(mem) < 2:
            continue
        parts.append(scale_hold(bloc_signal(lp, mem, k), r, reb, target))
    W = sum(parts)
    return scale_hold(W, r, reb, target) if len(parts) > 1 else W


def h10_net(W, lvl, cost_bp=1.0):
    r = ccy_returns(lvl)
    we = W.shift(1).fillna(0.0)
    turn = (we - we.shift(1).fillna(0.0)).abs().sum(axis=1)
    return (we * r).sum(axis=1) - turn * cost_bp / 1e4


def main():
    px = load_px()
    lvl = usd_per_ccy(px)
    h = h10_fx().loc["1984-01":"2009-12-31"].dropna(how="all").ffill()
    cot = pd.read_parquet(os.path.join(HERE, "..", "cot-positioning", "05_final_returns.parquet"))["net"]
    rows, nets = [], {}
    for bloc in ("BOTH", "COM", "EUR"):
        for k in (6, 3, 12, "combo"):
            for freq in ("M", "W"):
                name = f"{bloc}_k{k}_{freq}"
                W = book(lvl, bloc, k, freq)
                net, _, _, st = backtest(W, px, cost=None, name=name)
                t = split_table(net)
                Wa = book(h.loc[:"1998-12-31"], bloc, k, freq, drop=("EUR",))
                Wb = book(h.loc["1998-01-01":], bloc, k, freq)
                na = h10_net(Wa, h.loc[:"1998-12-31"]).loc["1986":]
                nb = h10_net(Wb, h.loc["1998-01-01":]).loc["2000":]
                nets[name] = net
                rows.append({"spec": name, "full": t.loc["FULL", "Sharpe"], "IS": t.loc["IS", "Sharpe"],
                             "OOS": t.loc["OOS", "Sharpe"], "t": t.loc["FULL", "t_NW"],
                             "MaxDD": st["MaxDD"], "Turn": st["Turnover_ann"], "Cost_bp": st["CostDrag_bp"],
                             "H10_86_98": perf_stats(na, ann=ANN)["Sharpe"],
                             "H10_00_09": perf_stats(nb, ann=ANN)["Sharpe"],
                             "rho_COT": net.corr(cot.reindex(net.index))})
                print({k2: (round(v, 2) if isinstance(v, float) else v) for k2, v in rows[-1].items()}, flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(HERE, "01_screen.csv"), index=False)
    pd.DataFrame(nets).to_parquet(os.path.join(HERE, "01_screen_nets.parquet"))
    print(out.round(2).to_string())


if __name__ == "__main__":
    main()
