"""fed-liquidity-dollar -- 01 screen. Hypotheses and variants fixed before the first run.

Idea. "Net liquidity" = Fed total assets - Treasury General Account - overnight reverse
repo (WALCL - WTREGEN - RRPONTSYD), a popular macro-desk / social-media liquidity gauge.
Growth in dollar liquidity (reserves the banking system can lend out, dollar funding
supply) should weaken the dollar: more dollars chasing the same foreign assets, lower
dollar convenience yield (Jiang-Krishnamurthy-Lustig 2021). Rival: it is noise for FX.
  H1  basket: z(k-week change in net liquidity / total assets, 156w) -> short the dollar
      against an equal-weight basket of the 7 currencies, weight clip(z/2, +-1).
  H2  relative QE on EURUSD: Fed minus ECB k-week balance-sheet growth -> long EUR.
Grid: measure {NL, WALCL only} x k {4, 13} for H1 (4), k {4, 13} for H2 (2) = 6 configs.

Timing. H.4.1 is the Wednesday level released Thursday 16:30 ET (later in a few
holiday weeks); RRP is published the same day ~13:15 ET. A Wednesday value is used only
from the Monday =X row 5 days later. The ECB weekly statement (as of Friday) is
published the following Tuesday: used from the Monday 10 days later. Rebalance on the
first =X row of each ISO week; 5 % vol (EWMA 126d, re-set weekly); measured costs.
Samples: `=X` 2010-26 (IS 2010-19 / OOS 2020-26); Fed H.10 2004-2009 at 1 bp.
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "shared"))
from fx_panel import ANN, CCYS, backtest, load_px, split_table, usd_per_ccy  # noqa: E402
from macro_data import fred, h10_fx  # noqa: E402
from research_lib import perf_stats  # noqa: E402


def avail_on(series, idx, days):
    s = series.copy()
    s.index = s.index + pd.Timedelta(days=days)
    return s.reindex(s.index.union(idx)).ffill().reindex(idx)


def liquidity():
    walcl = fred("WALCL")
    tga = fred("WTREGEN").reindex(walcl.index)
    rrp = fred("RRPONTSYD").reindex(walcl.index.union(fred("RRPONTSYD").index)).ffill().reindex(walcl.index).fillna(0.0) * 1000.0
    nl = walcl - tga - rrp
    return walcl, nl


def zs(x, win=156, minp=52):
    return (x - x.rolling(win, min_periods=minp).mean()) / x.rolling(win, min_periods=minp).std()


def weekly_scale(Wc, lvl, target=0.05, halflife=126, cap=3.0):
    idx = lvl.index
    rows = pd.Series(idx, index=idx)
    first = rows.groupby(idx.to_period("W-SUN")).transform("min").eq(rows).values
    Wc = Wc.reindex(idx).where(np.repeat(first[:, None], Wc.shape[1], axis=1)).ffill().fillna(0.0)
    r = lvl.pct_change(fill_method=None).fillna(0.0)
    g = (Wc.shift(1).fillna(0.0) * r).sum(axis=1)
    v = g.ewm(halflife=halflife, min_periods=60).std() * np.sqrt(ANN)
    k = pd.Series(np.where(first, (target / v).clip(upper=cap), np.nan), index=idx).ffill().fillna(0.0)
    return Wc.mul(k, axis=0)


def h10_net(W, lvl, cost_bp=1.0):
    r = lvl.pct_change(fill_method=None).fillna(0.0)
    we = W.shift(1).fillna(0.0)
    turn = (we - we.shift(1).fillna(0.0)).abs().sum(axis=1)
    return (we * r).sum(axis=1) - turn * cost_bp / 1e4


def books(idx):
    walcl, nl = liquidity()
    ecb = fred("ECBASSETSW")
    out = {}
    for meas, x in (("NL", nl), ("WALCL", walcl)):
        for k in (4, 13):
            z = zs((x - x.shift(k)) / walcl.shift(k))
            s = (z / 2).clip(-1, 1)
            sr = avail_on(s, idx, 5)
            out[f"H1_{meas}_k{k}"] = pd.DataFrame({c: sr / len(CCYS) for c in CCYS})
    for k in (4, 13):
        gf = np.log(walcl).diff(k)
        ge = np.log(ecb).diff(k)
        zf = avail_on(zs(gf), idx, 5)
        ze = avail_on(zs(ge), idx, 10)
        s = ((zf - ze) / 2).clip(-1, 1)
        W = pd.DataFrame(0.0, index=idx, columns=CCYS)
        W["EUR"] = s
        out[f"H2_FedECB_k{k}"] = W
    return out


def main():
    px = load_px()
    lvl = usd_per_ccy(px)
    h = h10_fx().loc["2003-01":"2009-12-31"].dropna(how="all").ffill()
    rows = []
    bx, bh = books(lvl.index), books(h.index)
    for name in bx:
        W = weekly_scale(bx[name], lvl)
        net, _, _, st = backtest(W, px, cost=None, name=name)
        t = split_table(net)
        nh = h10_net(weekly_scale(bh[name], h), h).loc["2004":]
        rows.append({"spec": name, "full": t.loc["FULL", "Sharpe"], "IS": t.loc["IS", "Sharpe"],
                     "OOS": t.loc["OOS", "Sharpe"], "t": t.loc["FULL", "t_NW"], "MaxDD": st["MaxDD"],
                     "Turn": st["Turnover_ann"], "Cost_bp": st["CostDrag_bp"],
                     "H10_04_09": perf_stats(nh, ann=ANN)["Sharpe"]})
        print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in rows[-1].items()}, flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(HERE, "01_screen.csv"), index=False)
    print(out.round(2).to_string())


if __name__ == "__main__":
    main()
