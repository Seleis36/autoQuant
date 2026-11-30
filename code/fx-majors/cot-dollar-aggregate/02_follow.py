"""cot-dollar-aggregate -- 02 the rival sign, declared AFTER 01 rejected the contrarian bet.

01: fading aggregate speculative dollar positioning loses on `=X` (-0.15 to -0.28) and on
H.10 2000-09 (-0.33 to -0.85). The mirror -- follow speculators on the dollar LEVEL -- is
therefore +0.2 / +0.85. Post hoc, so the question is only whether it is something other
than dollar trend-following (speculators chase trends). 6 configurations:
  F_COMP     follow, composite of the FX groups (= -01 primary, costs charged again)
  F_LEVEL    follow, level legs only;  F_CHANGE  follow, 4-week change legs only
  TS13/TS52  control: dollar-basket time-series momentum, sign of the 13 / 52-week return
  F_RESID    F_COMP signal residualised on the TS13 + TS52 z-signals (rolling 156-week OLS
             on the weekly grid, past data only)
"""
import importlib
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
s1 = importlib.import_module("01_screen")
from fetch_cot_fx import fetch_legacy, fetch_tff, on_fx_rows, report_avail  # noqa: E402
from fx_panel import ANN, backtest, load_px, split_table, usd_per_ccy  # noqa: E402
from macro_data import h10_fx  # noqa: E402
from research_lib import perf_stats  # noqa: E402


def follow_signals(lg, tf, usd_px):
    nc = s1.agg_share(lg, "nc", usd_px)
    lev = s1.agg_share(tf, "lev", usd_px)
    am = s1.agg_share(tf, "am", usd_px)
    ix = sorted(set(nc.index) | set(lev.index) | set(am.index))
    lv = pd.concat([s1.zs(x).reindex(ix).ffill() for x in (nc, lev, am)], axis=1).mean(axis=1)
    ch = pd.concat([s1.zs(x.diff(4)).reindex(ix).ffill() for x in (nc, lev, am)], axis=1).mean(axis=1)
    return {"F_COMP": (lv + ch) / 2, "F_LEVEL": lv, "F_CHANGE": ch}


def ts_sig(lvl, weeks):
    lb = np.log(lvl).mean(axis=1)                       # log equal-weight basket vs USD
    r = lb - lb.shift(5 * weeks)
    return r / (lb.diff().rolling(252, min_periods=120).std() * np.sqrt(5 * weeks))


def resid(y, X, win=156 * 5):
    out = pd.Series(np.nan, index=y.index)
    rows = pd.Series(y.index, index=y.index)
    first = rows.groupby(y.index.to_period("W-SUN")).transform("min").eq(rows).values
    Yw, Xw = y[first], X[first]
    for i in range(52, len(Yw)):
        a = max(0, i - 156)
        yy, xx = Yw.iloc[a:i], Xw.iloc[a:i]
        m = yy.notna() & xx.notna().all(axis=1)
        if m.sum() < 40 or Xw.iloc[i].isna().any() or np.isnan(Yw.iloc[i]):
            continue
        A = np.column_stack([np.ones(m.sum()), xx[m].values])
        b = np.linalg.lstsq(A, yy[m].values, rcond=None)[0]
        out.loc[Yw.index[i]] = Yw.iloc[i] - b[0] - Xw.iloc[i].values @ b[1:]
    return out


def run(name, sig, lvl, px, h, sig_h, rows, nets, cot):
    W = s1.book(sig, lvl)
    net, _, _, st = backtest(W, px, cost=None, name=name)
    t = split_table(net)
    nh = s1.h10_net(s1.book(sig_h, h), h).loc["2000":] if sig_h is not None else pd.Series(dtype=float)
    nets[name] = net
    rows.append({"spec": name, "full": t.loc["FULL", "Sharpe"], "IS": t.loc["IS", "Sharpe"],
                 "OOS": t.loc["OOS", "Sharpe"], "t": t.loc["FULL", "t_NW"], "Turn": st["Turnover_ann"],
                 "H10_00_09": perf_stats(nh, ann=ANN)["Sharpe"] if len(nh) else np.nan,
                 "rho_COT": net.corr(cot.reindex(net.index))})


def main():
    lg, tf = fetch_legacy(), fetch_tff()
    avail = pd.concat([report_avail(lg), report_avail(tf)]).groupby(level=0).max()
    px = load_px()
    lvl = usd_per_ccy(px)
    h = h10_fx().loc["1998-01":"2009-12-31"].dropna(how="all").ffill()
    usd_px = pd.concat([h.loc[:"2010-07-31"], lvl.loc["2010-08-01":]]).sort_index()
    usd_px = usd_px[~usd_px.index.duplicated(keep="last")]
    F = follow_signals(lg, tf, usd_px)
    cot = pd.read_parquet(os.path.join(HERE, "..", "cot-positioning", "05_final_returns.parquet"))["net"]
    on = lambda s, idx: on_fx_rows(s.to_frame("s"), idx, avail)["s"]
    rows, nets = [], {}
    for k, s in F.items():
        run(k, on(s, lvl.index), lvl, px, h, on(s, h.index), rows, nets, cot)
    for wk in (13, 52):
        run(f"TS{wk}", ts_sig(lvl, wk), lvl, px, h, ts_sig(h, wk), rows, nets, cot)
    X = pd.concat([ts_sig(lvl, 13), ts_sig(lvl, 52)], axis=1)
    run("F_RESID", resid(on(F["F_COMP"], lvl.index), X), lvl, px, h, None, rows, nets, cot)
    print("corr F_COMP vs TS13 / TS52 returns:", round(nets["F_COMP"].corr(nets["TS13"]), 2),
          round(nets["F_COMP"].corr(nets["TS52"]), 2))
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(HERE, "02_follow.csv"), index=False)
    print(out.round(2).to_string())


if __name__ == "__main__":
    main()
