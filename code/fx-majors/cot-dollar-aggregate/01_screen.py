"""cot-dollar-aggregate -- 01 screen. Hypotheses and grid fixed before the first run.

Idea. Every Friday the market reads the "aggregate IMM dollar position": speculators'
net exposure across the CME currency futures, converted to USD. The deployed
`cot-positioning` book demeans its signal across the 7 currencies, so it is USD-neutral
and never uses this dimension. Positioning reversal (crowded trades unwind; fresh
positioning overshoots) should apply to the dollar LEVEL as well:
  H1 (contrarian): when speculators are aggregate-long foreign currency (short USD) at an
     extreme, or have just built that position, the dollar subsequently strengthens.
Measures (USD notional; contract sizes EUR 125k, JPY 12.5m, GBP 62.5k, AUD/CAD/NZD 100k,
CHF 125k; priced at the report date's =X close):
  agg_g = sum_c net_c * size_c * px_c / sum_c OI_c * size_c * px_c   (foreign-long share)
for g in {legacy non-commercials (NC), TFF leveraged funds (LEV), TFF asset managers (AM)};
plus DX = net share of OI of the ICE US dollar index future (sign flipped: long DX = long USD).
Legs per group: -z(level, 156w), -z(4-week change); the composite is the mean of all
legs, as in the deployed book.
Book: weight on each of the 7 currencies vs USD = s / 7, s = clip(signal / 2, +-1), fixed
5 % ex-ante risk on the equal-weight basket (EWMA-60 vol), weekly (first =X row of the ISO
week, latest report released before its 00:00 UTC stamp). Measured costs.
Grid: {NC, LEV, AM, DX, composite-of-FX-groups (NC+LEV+AM), composite-all (+DX)} = 6;
primary = composite-of-FX-groups. `=X` 2010-26 (IS/OOS), Fed H.10 2000-09 at 1 bp
(LEV/AM from 2006-06, so H.10 2007-09 for those).
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "shared"))
from fetch_cot_fx import fetch_legacy, fetch_tff, on_fx_rows, report_avail  # noqa: E402
from fx_panel import ANN, CCYS, backtest, load_px, split_table, usd_per_ccy  # noqa: E402
from macro_data import h10_fx  # noqa: E402
from research_lib import perf_stats  # noqa: E402

SIZE = {"EUR": 125_000, "JPY": 12_500_000, "GBP": 62_500, "AUD": 100_000, "CAD": 100_000,
        "CHF": 125_000, "NZD": 100_000}


def zs(x, win=156, minp=52):
    return (x - x.rolling(win, min_periods=minp).mean()) / x.rolling(win, min_periods=minp).std()


def agg_share(df, grp, usd_px):
    """Aggregate foreign-long share in USD notional, on the report-date grid."""
    d = df[df["ccy"].isin(CCYS)].copy()
    px = usd_px.reindex(usd_px.index.union(d["date"].unique())).ffill()
    d["px"] = [px.at[t, c] for t, c in zip(d["date"], d["ccy"])]
    d["k"] = d["ccy"].map(SIZE) * d["px"]
    d["net"] = (d[f"{grp}_long"] - d[f"{grp}_short"]) * d["k"]
    d["oi_usd"] = d["oi"] * d["k"]
    g = d.groupby("date")
    full = g["ccy"].nunique() >= 6          # report dates with (almost) the whole set
    return (g["net"].sum() / g["oi_usd"].sum())[full]


def dx_share(df, grp):
    d = df[df["ccy"] == "USD"].set_index("date")
    return -(d[f"{grp}_long"] - d[f"{grp}_short"]) / d["oi"]          # foreign-long sign


def legs(x, dh=4):
    return [-zs(x), -zs(x.diff(dh))]


def signals(lg, tf, usd_px):
    nc = agg_share(lg, "nc", usd_px)
    lev = agg_share(tf, "lev", usd_px)
    am = agg_share(tf, "am", usd_px)
    dx = dx_share(lg, "nc")
    S = {"NC": legs(nc), "LEV": legs(lev), "AM": legs(am), "DX": legs(dx)}
    out = {k: sum(v) / len(v) for k, v in S.items()}
    ix = sorted(set().union(*[s.index for s in out.values()]))
    al = lambda keys: pd.concat([l.reindex(ix).ffill() for k in keys for l in S[k]], axis=1).mean(axis=1)
    out["COMP_FX"] = al(["NC", "LEV", "AM"])
    out["COMP_ALL"] = al(["NC", "LEV", "AM", "DX"])
    return out


def book(sig_rows, lvl, risk=0.05):
    idx = lvl.index
    rows = pd.Series(idx, index=idx)
    first = rows.groupby(idx.to_period("W-SUN")).transform("min").eq(rows).values
    s = (sig_rows / 2).clip(-1, 1).where(first).ffill().fillna(0.0)
    b = lvl.pct_change(fill_method=None).mean(axis=1)
    vol = b.ewm(span=60, min_periods=40).std() * np.sqrt(ANN)
    w = (s * risk / vol).where(first).ffill().fillna(0.0)
    return pd.DataFrame({c: w / len(lvl.columns) for c in lvl.columns})


def h10_net(W, lvl, cost_bp=1.0):
    r = lvl.pct_change(fill_method=None).fillna(0.0)
    we = W.shift(1).fillna(0.0)
    turn = (we - we.shift(1).fillna(0.0)).abs().sum(axis=1)
    return (we * r).sum(axis=1) - turn * cost_bp / 1e4


def main():
    lg, tf = fetch_legacy(), fetch_tff()
    avail = pd.concat([report_avail(lg), report_avail(tf)]).groupby(level=0).max()
    px = load_px()
    lvl = usd_per_ccy(px)
    h = h10_fx().loc["1998-01":"2009-12-31"].dropna(how="all").ffill()
    usd_px = pd.concat([h.loc[:"2010-07-31"], lvl.loc["2010-08-01":]]).sort_index()
    usd_px = usd_px[~usd_px.index.duplicated(keep="last")]
    S = signals(lg, tf, usd_px)
    cot = pd.read_parquet(os.path.join(HERE, "..", "cot-positioning", "05_final_returns.parquet"))["net"]
    rows, nets = [], {}
    for name in ("COMP_FX", "NC", "LEV", "AM", "DX", "COMP_ALL"):
        W = book(on_fx_rows(S[name].to_frame("s"), lvl.index, avail)["s"], lvl)
        net, _, _, st = backtest(W, px, cost=None, name=name)
        t = split_table(net)
        Wh = book(on_fx_rows(S[name].to_frame("s"), h.index, avail)["s"], h)
        nh = h10_net(Wh, h).loc["2000":]
        nets[name] = net
        rows.append({"spec": name, "full": t.loc["FULL", "Sharpe"], "IS": t.loc["IS", "Sharpe"],
                     "OOS": t.loc["OOS", "Sharpe"], "t": t.loc["FULL", "t_NW"], "Vol": st["Vol"],
                     "MaxDD": st["MaxDD"], "Turn": st["Turnover_ann"], "Cost_bp": st["CostDrag_bp"],
                     "H10_00_09": perf_stats(nh, ann=ANN)["Sharpe"],
                     "H10_07_09": perf_stats(nh.loc["2007":], ann=ANN)["Sharpe"],
                     "rho_COT": net.corr(cot.reindex(net.index))})
        print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in rows[-1].items()}, flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(HERE, "01_screen.csv"), index=False)
    pd.DataFrame(nets).to_parquet(os.path.join(HERE, "01_screen_nets.parquet"))
    b = (nets["COMP_FX"] + cot.reindex(nets["COMP_FX"].index).fillna(0.0))
    print("COT + COMP_FX (sum of two ~5% books):", split_table(b)["Sharpe"].round(2).to_dict(),
          "| COT alone:", split_table(cot.loc["2010":])["Sharpe"].round(2).to_dict())
    print(out.round(2).to_string())


if __name__ == "__main__":
    main()
