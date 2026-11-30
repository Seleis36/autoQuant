"""volume-conditioned-reversal -- 01 screen. Hypotheses, grid and primary fixed before
the first run.

Idea (Cespa, Gargano, Riddiough & Sarno, "Foreign Exchange Volume", RFS 2022; theory:
Campbell-Grossman-Wang 1993, Llorente-Michaely-Saar-Wang 2002). Daily currency returns
partially reverse when they come on abnormally LOW volume (liquidity/inventory-driven
moves, the dealer is paid to warehouse them) and reverse less, or continue, on HIGH
abnormal volume (informed trading). The earlier fx-majors screen found unconditional
1-day cross-sectional reversal at gross Sharpe 0.48, killed by a flat 2 bp cost; with
the measured ~0.2-1 bp half-spreads and volume conditioning to concentrate the bets,
it may survive.

Volume proxy: Dukascopy's own ECN volume per pair and UTC day (CLS volume is not free).
AV_R = log V_R - mean log V over the previous 20 rows; z_R = r_R / EWMA-60 vol (to R-1).

Books (cross-sectional, signal demeaned across currencies => USD-neutral, sum|w| = 1,
scaled to 5 % vol by the EWMA (halflife 60) of the unit book's past returns, cap 4):
  C0  control: s = -z                                  (unconditional reversal)
  V1  PRIMARY: s = -z * 1[AV < 0]                      (fade low-volume moves only)
  V2  s = z * clip(AV / sd252(AV), -2, 2)               (low-vol -> fade, high-vol -> follow)
  V3  s = b z + c z AVn, (b, c) from a pooled regression of next-row XS-demeaned z,
      refit at each month start on all rows before it (expanding, >= 500 rows)
x  {raw (re-set every row), smoothed (EWMA span 3 of the unit weights)}
x  universe {G7 = the 7 majors, G9 = + NOK, SEK}             = 16 configurations
+ primary with AV weekday-adjusted, primary with AV demeaned across currencies,
  primary lagged one extra row (latency check)                = 19.
Returns and costs: Dukascopy mid at the 00:00 UTC print (= the `=X` row instant), each
trade charged the half-spread measured at that print that day. IS 2010-19 / OOS 2020-26.
Cross-check of the primary on `=X` from 2010-08 (before that Yahoo's rows are not the
00:00 UTC quote) with the frozen measured cost table.
Diagnostic: pooled regression z_{R+1} = b z_R + c z_R AVn_R + d AVn_R (date-demeaned),
standard errors clustered by date, per sub-period.
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "shared"))
from panel import G7, G9, abnormal_volume, load_panel  # noqa: E402
from fx_panel import ANN, IS_END, OOS_START, backtest as fx_backtest, load_px, split_table  # noqa: E402
from research_lib import perf_stats  # noqa: E402


def zret(ret, span=60):
    return ret / ret.ewm(span=span, min_periods=40).std().shift(1)


def unit(s):
    d = s.sub(s.mean(axis=1), axis=0)
    return d.div(d.abs().sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)


def run_book(Wu, ret, hs, target=0.05, halflife=60, cap=4.0):
    """Wu: unit weights decided at row R (info <= 00:00 UTC R), held R -> R+1."""
    r = ret.fillna(0.0)
    g = (Wu.shift(1) * r).sum(axis=1)
    v = g.ewm(halflife=halflife, min_periods=60).std() * np.sqrt(ANN)
    k = (target / v).clip(upper=cap).fillna(0.0)
    W = Wu.mul(k, axis=0)
    gross = (W.shift(1) * r).sum(axis=1)
    cost = ((W - W.shift(1)).abs() * hs.ffill()).sum(axis=1).shift(1) / 1e4
    net = (gross - cost.fillna(0.0)).loc["2010-03":]
    turn = (W - W.shift(1)).abs().sum(axis=1).loc["2010-03":]
    return net, W, turn, cost.loc["2010-03":]


def pooled_fit(z, x, y):
    """OLS of y on [z, x] (all date-demeaned, stacked). Returns (b, c)."""
    Z, X, Y = z.stack(), x.stack(), y.stack()
    m = Z.notna() & X.notna() & Y.notna()
    A = np.column_stack([Z[m], X[m]])
    return np.linalg.lstsq(A, Y[m].values, rcond=None)[0]


def walk_forward(z, avn, min_rows=500):
    dm = lambda f: f.sub(f.mean(axis=1), axis=0)
    zd, xd = dm(z), dm(z * avn)
    yd = dm(z.shift(-1))
    s = pd.DataFrame(np.nan, index=z.index, columns=z.columns)
    idx = z.index
    starts = pd.Series(idx, index=idx).groupby(idx.to_period("M")).transform("min").eq(pd.Series(idx, index=idx))
    coefs = {}
    b = c = None
    for i, t in enumerate(idx):
        if starts.iloc[i] and i >= min_rows:
            # rows strictly before t; y at row j uses z_{j+1} which is known at j+1 <= i
            b, c = pooled_fit(zd.iloc[:i - 1], xd.iloc[:i - 1], yd.iloc[:i - 1])
            coefs[t] = (b, c)
        if b is not None:
            s.iloc[i] = b * zd.iloc[i] + c * xd.iloc[i]
    return s, pd.DataFrame(coefs, index=["b", "c"]).T


def clustered_reg(z, avn, y):
    dm = lambda f: f.sub(f.mean(axis=1), axis=0)
    cols = {"z": dm(z), "zAV": dm(z * avn), "AV": dm(avn)}
    df = pd.concat({k: v.stack() for k, v in cols.items()}, axis=1)
    df["y"] = dm(y).stack()
    df = df.dropna()
    X = df[["z", "zAV", "AV"]].values
    Y = df["y"].values
    beta = np.linalg.lstsq(X, Y, rcond=None)[0]
    e = Y - X @ beta
    XtX_inv = np.linalg.inv(X.T @ X)
    sc = pd.DataFrame(X * e[:, None], index=df.index.get_level_values(0)).groupby(level=0).sum().values
    V = XtX_inv @ (sc.T @ sc) @ XtX_inv
    return pd.Series(beta, index=["b_z", "c_zAV", "d_AV"]), pd.Series(beta / np.sqrt(np.diag(V)), index=["t_z", "t_zAV", "t_AV"])


def split3(net):
    return {"full": perf_stats(net, ann=ANN)["Sharpe"], "IS": perf_stats(net.loc[:IS_END], ann=ANN)["Sharpe"],
            "OOS": perf_stats(net.loc[OOS_START:], ann=ANN)["Sharpe"], "t": perf_stats(net, ann=ANN)["t_NW"]}


def main():
    P = load_panel(G9)
    ret, vol, hs = P["ret"], P["vol"], P["hs"]
    cot = pd.read_parquet(os.path.join(HERE, "..", "cot-positioning", "05_final_returns.parquet"))["net"]

    # ---- diagnostic regression
    diag = []
    for univ, cc in (("G7", G7), ("G9", G9)):
        z = zret(ret[cc])
        av = abnormal_volume(vol[cc])
        avn = (av / av.rolling(252, min_periods=60).std().shift(1)).clip(-3, 3)
        for lab, a, b in (("2010-19", "2010-03", IS_END), ("2020-26", OOS_START, None), ("all", "2010-03", None)):
            beta, tt = clustered_reg(z.loc[a:b], avn.loc[a:b], z.shift(-1).loc[a:b])
            diag.append({"univ": univ, "period": lab, **beta.round(4).to_dict(), **tt.round(2).to_dict()})
    print(pd.DataFrame(diag).to_string(), flush=True)
    pd.DataFrame(diag).to_csv(os.path.join(HERE, "01_regression.csv"), index=False)

    rows, nets = [], {}

    def record(name, Wu, cc, extra=None):
        net, W, turn, cost = run_book(Wu, ret[cc], hs[cc])
        st = perf_stats(net, ann=ANN)
        nets[name] = net
        rows.append({"spec": name, **{k: round(v, 3) for k, v in split3(net).items()},
                     "MaxDD": round(st["MaxDD"], 3), "Turn": round(turn.sum() / (len(turn) / ANN), 1),
                     "Cost_bp": round(cost.sum() / (len(cost) / ANN) * 1e4, 1),
                     "Gross": round(perf_stats(net + cost.reindex(net.index).fillna(0), ann=ANN)["Sharpe"], 3),
                     "rho_COT": round(net.corr(cot.reindex(net.index)), 2), **(extra or {})})
        print(rows[-1], flush=True)
        return W

    Wprim = None
    for univ, cc in (("G7", G7), ("G9", G9)):
        z = zret(ret[cc])
        av = abnormal_volume(vol[cc])
        avn = (av / av.rolling(252, min_periods=60).std().shift(1)).clip(-2, 2)
        sigs = {"C0": -z, "V1": (-z).where(av < 0, 0.0), "V2": z * avn}
        s3, coefs = walk_forward(z, avn.clip(-3, 3))
        sigs["V3"] = s3
        if univ == "G7":
            coefs.to_csv(os.path.join(HERE, "01_v3_coefs.csv"))
        for k, s in sigs.items():
            Wu = unit(s)
            for sm in ("raw", "sm3"):
                Wx = Wu if sm == "raw" else Wu.ewm(span=3).mean()
                W = record(f"{k}_{sm}_{univ}", Wx, cc)
                if (k, sm, univ) == ("V1", "raw", "G7"):
                    Wprim = W
        if univ == "G7":
            avd = abnormal_volume(vol[cc], dow=True)
            record("V1_raw_G7_dowAV", unit((-z).where(avd < 0, 0.0)), cc)
            avx = av.sub(av.mean(axis=1), axis=0)
            record("V1_raw_G7_xsAV", unit((-z).where(avx < 0, 0.0)), cc)
            record("V1_raw_G7_lag1", unit((-z).where(av < 0, 0.0)).shift(1).fillna(0.0), cc)

    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(HERE, "01_screen.csv"), index=False)
    pd.DataFrame(nets).to_parquet(os.path.join(HERE, "01_screen_nets.parquet"))
    print(out.to_string())

    # ---- cross-check of the primary on =X (ticker space, frozen measured costs), 2010-08+
    px = load_px()
    Wc = Wprim.reindex(px.index).fillna(0.0)
    net_x, _, _, stx = fx_backtest(Wc, px, cost=None)
    net_x = net_x.loc["2010-08":]
    print("primary on =X 2010-08+:", split_table(net_x)["Sharpe"].round(2).to_dict(),
          "corr with Dukascopy-mid version:", round(net_x.corr(nets["V1_raw_G7"].reindex(net_x.index)), 3))


if __name__ == "__main__":
    main()
