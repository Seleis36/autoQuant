"""real-fx-value -- 02 re-framings, declared after 01 showed IS ~0.5 / OOS ~-0.5.

01's OOS loss is the yen: cheapest in real terms all through 2020-24 and getting cheaper.
Two context filters, both fixed before running (4 configurations):
  R1  trend-confirmed value: keep a currency's V10 position only when its 3-month REER
      change (same publication lag) points the same way as the value signal, i.e. the
      cheap currency has started to recover ("don't catch the falling knife").
  R2  extremes only: cross-sectional z of V10; positions only where |z| > 1.
"""
import importlib
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
s1 = importlib.import_module("01_screen")
from fx_panel import ANN, backtest, load_px, split_table, vol_scale  # noqa: E402
from research_lib import perf_stats  # noqa: E402
from macro_data import h10_fx  # noqa: E402
from fetch_bis_eer import bis_eer  # noqa: E402


def weights(sig, mom, mode, univ, drop=()):
    cols = s1.G8 if univ == "G8" else s1.CCYS
    s = sig[cols].drop(columns=[c for c in drop if c in cols])
    m = mom[s.columns]
    d = s.sub(s.mean(axis=1), axis=0)
    if mode == "R1":
        md = m.sub(m.mean(axis=1), axis=0)
        d = d.where(np.sign(d) == np.sign(md), 0.0)
    elif mode == "R2":
        z = d.div(s.std(axis=1), axis=0)
        d = d.where(z.abs() > 1.0, 0.0)
    d = d.sub(d.mean(axis=1), axis=0) if mode == "R2" else d
    w = d.div(d.abs().sum(axis=1).replace(0, np.nan), axis=0)
    return w.reindex(columns=s1.CCYS).fillna(0.0)


def main():
    px = load_px()
    h10 = h10_fx().loc["1985-06":"2009-12-31"].dropna(how="all").ffill()
    sig = s1.signal_m("V10", "RN")
    x = np.log(bis_eer("R", "N")[s1.G8])
    mom = s1.avail_monthly(x - x.shift(3))
    rows = []
    for mode in ("R1", "R2"):
        for univ in ("G8", "X7"):
            wm = weights(sig, mom, mode, univ)
            W = s1.on_rows(wm, px.index)
            fr = s1.first_rows(px.index)
            Wv = vol_scale(W, px, target=0.05, halflife=60)
            kk = (Wv.abs().sum(axis=1) / W.abs().sum(axis=1).replace(0, np.nan)).where(fr.values).ffill().fillna(0.0)
            net, _, _, st = backtest(W.mul(kk, axis=0), px, cost=None)
            t = split_table(net)
            wpre = weights(sig, mom, mode, univ, drop=("EUR",))
            wmh = pd.concat([wpre.loc[:"1998-12-31"], wm.loc["1999-01-01":]])
            nh, _ = s1.h10_backtest(s1.on_rows(wmh, h10.index), h10)
            nh = nh.loc["1986":]
            rows.append({"spec": mode, "univ": univ, "FX_full": t.loc["FULL", "Sharpe"],
                         "FX_IS": t.loc["IS", "Sharpe"], "FX_OOS": t.loc["OOS", "Sharpe"],
                         "MaxDD": st["MaxDD"], "Turn": st["Turnover_ann"],
                         "H10_86_99": perf_stats(nh.loc[:"1999"], ann=ANN)["Sharpe"],
                         "H10_00_09": perf_stats(nh.loc["2000":], ann=ANN)["Sharpe"]})
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(HERE, "02_reframe.csv"), index=False)
    print(out.round(2).to_string())


if __name__ == "__main__":
    main()
