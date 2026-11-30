"""fed-liquidity-dollar -- 02 re-framing, declared after 01.

01: net liquidity (k = 13) 0.37 full / 0.38 IS / 0.36 OOS on `=X`, but -0.55 on H.10
2004-09: in Sep-Dec 2008 the balance sheet doubled through emergency lending and dollar
swap lines -- a response to a dollar SHORTAGE, during which the dollar rallied.
Re-framing: measure liquidity from securities held outright only (QE / QT, policy-chosen
supply of reserves), not from crisis lending:
  R1  QE-NL = WSHOSHO - WTREGEN - RRP, k in {4, 13}   (2 configurations)
  R2  01's NL with the swap lines (SWPT) and crisis lending removed is R1 by construction;
      as a regime check instead, 01's H1_NL_k13 flattened when VIX (previous US close)
      > 30 (1 configuration).
"""
import importlib
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
s1 = importlib.import_module("01_screen")
from fx_panel import ANN, CCYS, backtest, lag_to_fx, load_px, split_table, usd_per_ccy  # noqa: E402
from macro_data import fred, h10_fx  # noqa: E402
from research_lib import load_series, perf_stats  # noqa: E402


def qe_books(idx, vix=None):
    walcl, nl = s1.liquidity()
    sec = fred("WSHOSHO").reindex(walcl.index)
    tga = fred("WTREGEN").reindex(walcl.index)
    rrp = nl - (walcl - tga)                       # = -RRP (already aligned in 01)
    qe = sec - tga + rrp
    out = {}
    for k in (4, 13):
        z = s1.zs((qe - qe.shift(k)) / walcl.shift(k))
        sr = s1.avail_on((z / 2).clip(-1, 1), idx, 5)
        out[f"R1_QENL_k{k}"] = pd.DataFrame({c: sr / len(CCYS) for c in CCYS})
    if vix is not None:
        z = s1.zs((nl - nl.shift(13)) / walcl.shift(13))
        sr = s1.avail_on((z / 2).clip(-1, 1), idx, 5)
        sr = sr.where(vix.reindex(idx) <= 30, 0.0)
        out["R2_NL_k13_vix30"] = pd.DataFrame({c: sr / len(CCYS) for c in CCYS})
    return out


def main():
    px = load_px()
    lvl = usd_per_ccy(px)
    h = h10_fx().loc["2003-01":"2009-12-31"].dropna(how="all").ffill()
    v = pd.concat([load_series("^VIX", cache=True)["Close"]])
    try:
        vpre = pd.read_parquet(os.path.join(s1.__file__.rsplit("/code/", 1)[0], "data", "IDX_VIX_d_pre2010.parquet"))["Close"]
        v = pd.concat([vpre, v]).sort_index()
        v = v[~v.index.duplicated(keep="last")]
    except Exception:
        pass
    vx, vh = lag_to_fx(v, lvl.index), lag_to_fx(v, h.index)
    bx, bh = qe_books(lvl.index, vx), qe_books(h.index, vh)
    rows = []
    for name in bx:
        net, _, _, st = backtest(s1.weekly_scale(bx[name], lvl), px, cost=None)
        t = split_table(net)
        nh = s1.h10_net(s1.weekly_scale(bh[name], h), h).loc["2004":]
        rows.append({"spec": name, "full": t.loc["FULL", "Sharpe"], "IS": t.loc["IS", "Sharpe"],
                     "OOS": t.loc["OOS", "Sharpe"], "t": t.loc["FULL", "t_NW"], "MaxDD": st["MaxDD"],
                     "Turn": st["Turnover_ann"], "H10_04_09": perf_stats(nh, ann=ANN)["Sharpe"],
                     "H10_04_07": perf_stats(nh.loc[:"2007"], ann=ANN)["Sharpe"]})
        print(rows[-1], flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(HERE, "02_qe_only.csv"), index=False)
    print(out.round(2).to_string())


if __name__ == "__main__":
    main()
