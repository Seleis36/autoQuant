"""small-trader-cot -- 02 controls and re-framings, declared after 01.

01: composite fade 0.36 full / 0.08 IS / 0.77 OOS, rho 0.48 with the deployed COT book,
and the equal-risk blend with COT is worse than COT alone on the full sample.
  C1  how much is 4-week price reversal? corr of the NR 4w change with the 4w spot change,
      and the NR composite residualised (weekly XS regression) on the 4w price z.
  R1  NR composite residualised on the deployed COT composite signal -> orthogonal
      small-trader information.
  R2  extremes only: NR composite where |z| > 1.5, else 0.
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
from fx_panel import ANN, CCYS, backtest, load_px, split_table, usd_per_ccy  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "cot_strategy", os.path.join(HERE, "..", "cot-positioning", "strategy.py"))
cot_strategy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cot_strategy)


def xs_resid(y, x):
    """Row-by-row cross-sectional OLS residual of y on x (both demeaned)."""
    yd = y.sub(y.mean(axis=1), axis=0)
    xd = x.sub(x.mean(axis=1), axis=0)
    b = (yd * xd).sum(axis=1) / (xd * xd).sum(axis=1).replace(0, np.nan)
    return yd - xd.mul(b, axis=0)


def main():
    df = s1.fetch()
    avail = report_avail(df)
    px = load_px()
    lvl = usd_per_ccy(px)
    cot = pd.read_parquet(os.path.join(HERE, "..", "cot-positioning", "05_final_returns.parquet"))["net"]
    L = s1.legs(df)
    comp = on_fx_rows(L["composite"], lvl.index, avail)

    # C1 -- price reversal overlap (4-week = 20 rows log change, z over 156 weeks ~ 756 rows)
    lp = np.log(lvl)
    ch4 = lp - lp.shift(20)
    zp = (ch4 - ch4.rolling(756, min_periods=252).mean()) / ch4.rolling(756, min_periods=252).std()
    nrch = on_fx_rows(s1.nr_share(df).diff(4), lvl.index, avail)
    c = pd.concat([nrch.stack(), ch4.stack()], axis=1).dropna().corr().iloc[0, 1]
    print(f"C1 corr(NR 4w change, 4w spot change) = {c:.2f}")
    rev = -zp
    rows = {}
    for name, sig in (("NR_composite", comp), ("price_rev_4w", rev),
                      ("C1_NR_resid_on_price", xs_resid(comp, rev))):
        W = s1.weekly_book(sig, lvl)
        net, *_ = backtest(W, px, cost=None)
        rows[name] = split_table(net)["Sharpe"]

    # R1 -- residual on the deployed COT composite signal
    lg, tf = fetch_legacy(), fetch_tff()
    cav = pd.concat([report_avail(lg), report_avail(tf)]).groupby(level=0).max()
    csig = on_fx_rows(cot_strategy.signal(lg, tf), lvl.index, cav)
    W = s1.weekly_book(xs_resid(comp, csig), lvl)
    netr, *_ = backtest(W, px, cost=None)
    rows["R1_NR_resid_on_COT"] = split_table(netr)["Sharpe"]
    print("R1 rho with COT book:", round(netr.corr(cot.reindex(netr.index)), 2))
    b = (netr + cot.reindex(netr.index).fillna(0.0)) / 2
    rows["R1_blend_with_COT"] = split_table(b)["Sharpe"]

    # R2 -- extremes only
    W = s1.weekly_book(comp.where(comp.abs() > 1.5, 0.0), lvl)
    net2, *_ = backtest(W, px, cost=None)
    rows["R2_extremes"] = split_table(net2)["Sharpe"]
    rows["COT_alone"] = split_table(cot.loc["2010":])["Sharpe"]
    out = pd.DataFrame(rows).T
    out.to_csv(os.path.join(HERE, "02_controls.csv"))
    print(out.round(2).to_string())


if __name__ == "__main__":
    main()
