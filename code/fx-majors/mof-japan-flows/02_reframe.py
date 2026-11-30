"""mof-japan-flows -- 02 re-framing, declared after 01 (USDJPY ~0 for every measure).

Two horizons the weekly z-score of 1w/4w sums does not capture (4 configurations, USDJPY):
  S  flow SURPRISE: 1-week flow minus its trailing 13-week mean (news in the flow), z.
  A  slow ACCUMULATION: 13-week sum (quarterly positioning of lifers / pension funds), z.
for F1 (net LT inflow) and F2 (residents' foreign LT bonds), same signs and sizing as 01.
"""
import importlib
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
s1 = importlib.import_module("01_screen")
from fx_panel import ANN, backtest, load_px, split_table, usd_per_ccy  # noqa: E402
from macro_data import h10_fx  # noqa: E402
from research_lib import perf_stats  # noqa: E402


def sig_rows(d, meas, mode, idx):
    f, sg = s1.MEAS[meas]
    x = f(d)
    x = x - x.rolling(13).mean() if mode == "S" else x.rolling(13).sum()
    s = (sg * s1.zs(x) / 2).clip(-1, 1)
    s.index = s.index + pd.Timedelta(days=9)
    rows = pd.Series(idx, index=idx)
    first = rows.groupby(idx.to_period("W-SUN")).transform("min").eq(rows).values
    return s.reindex(s.index.union(idx)).ffill().reindex(idx).where(first).ffill()


def main():
    d = s1.fetch()
    px = load_px()
    lvl = usd_per_ccy(px)
    h = h10_fx().loc["2005-01":"2009-12-31"].dropna(how="all").ffill()
    rows = []
    for meas in ("F1", "F2"):
        for mode in ("S", "A"):
            net, _, _, st = backtest(s1.book(sig_rows(d, meas, mode, lvl.index), lvl), px, cost=None)
            t = split_table(net)
            nh = s1.h10_net(s1.book(sig_rows(d, meas, mode, h.index), h), h).loc["2006":]
            rows.append({"spec": f"{meas}_{mode}", "full": t.loc["FULL", "Sharpe"], "IS": t.loc["IS", "Sharpe"],
                         "OOS": t.loc["OOS", "Sharpe"], "t": t.loc["FULL", "t_NW"],
                         "Turn": st["Turnover_ann"], "H10_06_09": perf_stats(nh, ann=ANN)["Sharpe"]})
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(HERE, "02_reframe.csv"), index=False)
    print(out.round(2).to_string())


if __name__ == "__main__":
    main()
