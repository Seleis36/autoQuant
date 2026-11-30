"""small-trader-cot -- 01 screen. Hypotheses fixed before the first run.

Idea. The CFTC's "non-reportable" positions -- traders below the reporting threshold --
are the closest free, long-history proxy for retail FX speculation (CME e-micro and
small accounts). Retail FX traders are documented contrarians-who-lose / trend-chasers
(spot-btc's retail L/S account ratio worked contrarian at 1.25 OOS). Hypotheses:
  H1  contrarian: fade small traders' net share of OI -- level (-z, 156w) and 4-week
      change (-z), mean of the two legs (the template of the deployed cot-positioning).
  H1r rival: follow them (+ sign).
Note the identity NR net = -(NC net + C net) (long = short = OI): small-trader positioning
is a linear combination of the legacy speculator and hedger nets. Whether it carries
information beyond the deployed book is tested by the correlation with cot-positioning
and by an equal-risk blend.

Book: weekly (first =X row of the ISO week, report released strictly before the row's
00:00 UTC stamp), demeaned across the 7 currencies (USD-neutral), sum|w| = 1, 5 % vol
(EWMA 126d of the unit book, re-set weekly, cap 3). `=X` 2010-26 at measured costs
(IS 2010-19 / OOS 2020-26) and Fed H.10 1990-2009 weekly at 1 bp.
Configurations: legs {level, change, composite} x sign {fade, follow} = 6, + blend.
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "shared"))
sys.path.insert(0, HERE)
from fetch_cot_fx import on_fx_rows, report_avail  # noqa: E402
from fx_panel import ANN, CCYS, backtest, load_px, split_table, usd_per_ccy  # noqa: E402
from macro_data import h10_fx  # noqa: E402
from research_lib import perf_stats  # noqa: E402
from fetch_nr import fetch  # noqa: E402


def zs(x, win=156, minp=52):
    return (x - x.rolling(win, min_periods=minp).mean()) / x.rolling(win, min_periods=minp).std()


def nr_share(df):
    v = (df["nr_long"] - df["nr_short"]) / df["oi"]
    return df.assign(v=v).pivot_table(index="date", columns="ccy", values="v").reindex(columns=CCYS)


def legs(df, dh=4):
    s = nr_share(df)
    return {"level": -zs(s), "change": -zs(s.diff(dh)), "composite": (-zs(s) - zs(s.diff(dh))) / 2}


def weekly_book(sig_rows, lvl, target=0.05, halflife=126, cap=3.0, ccys=CCYS):
    idx = lvl.index
    s = sig_rows[ccys]
    s = s.sub(s.mean(axis=1), axis=0)
    unit = s.div(s.abs().sum(axis=1).replace(0, np.nan), axis=0).reindex(columns=CCYS).fillna(0.0)
    rows = pd.Series(idx, index=idx)
    first = rows.groupby(idx.to_period("W-SUN")).transform("min").eq(rows).values
    unit = unit[first].reindex(idx).ffill().fillna(0.0)
    r = lvl.pct_change(fill_method=None).fillna(0.0)
    g = (unit.shift(1).fillna(0.0) * r).sum(axis=1)
    v = g.ewm(halflife=halflife, min_periods=60).std() * np.sqrt(ANN)
    k = pd.Series(np.where(first, (target / v).clip(upper=cap), np.nan), index=idx).ffill().fillna(0.0)
    return unit.mul(k, axis=0)


def h10_net(W, lvl, cost_bp=1.0):
    r = lvl.pct_change(fill_method=None).fillna(0.0)
    we = W.shift(1).fillna(0.0)
    turn = (we - we.shift(1).fillna(0.0)).abs().sum(axis=1)
    return (we * r).sum(axis=1) - turn * cost_bp / 1e4


def main():
    df = fetch()
    avail = report_avail(df)
    px = load_px()
    lvl = usd_per_ccy(px)
    h = h10_fx().loc["1988-01":"2009-12-31"].dropna(how="all").ffill()
    cot = pd.read_parquet(os.path.join(HERE, "..", "cot-positioning", "05_final_returns.parquet"))["net"]
    L = legs(df)
    rows, nets = [], {}
    for leg, sig in L.items():
        for sign, sg in (("fade", 1.0), ("follow", -1.0)):
            name = f"{leg}_{sign}"
            W = weekly_book(sg * on_fx_rows(sig, lvl.index, avail), lvl)
            net, _, _, st = backtest(W, px, cost=None, name=name)
            t = split_table(net)
            sh = sg * on_fx_rows(sig, h.index, avail)
            Wa = weekly_book(sh.loc[:"1998-12-31"], h.loc[:"1998-12-31"], ccys=[c for c in CCYS if c != "EUR"])
            Wb = weekly_book(sh.loc["1998-06-01":], h.loc["1998-06-01":])
            na = h10_net(Wa, h.loc[:"1998-12-31"]).loc["1990":]
            nb = h10_net(Wb, h.loc["1998-06-01":]).loc["2000":]
            nets[name] = net
            rows.append({"spec": name, "full": t.loc["FULL", "Sharpe"], "IS": t.loc["IS", "Sharpe"],
                         "OOS": t.loc["OOS", "Sharpe"], "t": t.loc["FULL", "t_NW"], "MaxDD": st["MaxDD"],
                         "Turn": st["Turnover_ann"], "Cost_bp": st["CostDrag_bp"],
                         "H10_90_98": perf_stats(na, ann=ANN)["Sharpe"],
                         "H10_00_09": perf_stats(nb, ann=ANN)["Sharpe"],
                         "rho_COT": net.corr(cot.reindex(net.index))})
            print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in rows[-1].items()}, flush=True)
    out = pd.DataFrame(rows)
    # equal-risk blend of the composite fade with the deployed COT book (daily returns,
    # both are ~5 % vol books; blend re-scaled ex post only for the Sharpe comparison)
    b = (nets["composite_fade"] + cot.reindex(nets["composite_fade"].index).fillna(0.0)) / 2
    print("blend COT + NR composite:", split_table(b)["Sharpe"].round(2).to_dict(),
          "COT alone:", split_table(cot.loc["2010":])["Sharpe"].round(2).to_dict())
    out.to_csv(os.path.join(HERE, "01_screen.csv"), index=False)
    pd.DataFrame(nets).to_parquet(os.path.join(HERE, "01_screen_nets.parquet"))
    print(out.round(2).to_string())


if __name__ == "__main__":
    main()
