"""large-cap-blend-v2: the deployed 4-sleeve blend + the return-seasonality sleeve (SEAS).
Multipliers fixed on IS (2011-2017) only, the same rule as large-cap-sleeve-blend/calibrate.py:
m_k = (1/IS vol_k) / sum(1/IS vol) * L, L putting the return-level blend at 10 % IS vol.
Then the WEIGHT-level blend (trades net across sleeves), leave-one-out, cost sensitivity,
yearly Sharpe. Writes nets_v2_*.parquet (gitignored)."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); U = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(U, "shared")); sys.path.insert(0, os.path.join(U, "quality-value-composite"))
from modload import load
from xs_lib import xs_backtest
from common import splits_row

rm = load(os.path.join(U, "residual-momentum", "strategy.py"))
qvc = load(os.path.join(U, "quality-value-composite", "strategy.py"))
txt = load(os.path.join(U, "filing-text-changes", "strategy.py"))
rec = load(os.path.join(U, "index-reconstitution", "strategy.py"))
seas = load(os.path.join(U, "return-seasonality", "strategy.py"))
X = rm._panel_inputs()
Xs = seas.panel_inputs()
X.update({"pre_close": Xs["pre_close"], "earnings": Xs["earnings"]})
ret = X["close"].pct_change(fill_method=None).loc["2011-01-01":]
W = {"RM": rm.residual_momentum_weights(X).loc["2011-01-01":],
     "QVC": qvc.qvc_weights(X), "TXT": txt.text_weights(X), "REC": rec.recon_weights(X),
     "SEAS": seas.seasonal_weights(X)}
N = {}
for k, w in W.items():
    N[k], st = xs_backtest(w, ret.reindex(columns=w.columns), cost_bps=5.0)
    print(k, {a: round(b, 3) for a, b in splits_row(N[k], st).items()}, "avg gross %.2f" % st["AvgGross"], flush=True)
N = pd.DataFrame(N)
N.to_parquet(os.path.join(HERE, "nets_v2_sleeves.parquet"))


def mults(keep):
    iv = 1 / N.loc[:"2017", keep].std(); w = iv / iv.sum()
    L = 0.10 / ((N[keep] * w).sum(axis=1).loc[:"2017"].std() * np.sqrt(252))
    return (w * L), w, L


def wblend(mult):
    cols = sorted(set().union(*[W[k].columns for k in mult]))
    idx = W["RM"].index
    return sum(W[k].reindex(index=idx, columns=cols).fillna(0.0) * v for k, v in mult.items())


m5, w5, L5 = mults(list(W))
print("\nIS equal-risk weights", w5.round(3).to_dict(), " leverage x%.2f" % L5)
print("MULT =", m5.round(3).to_dict())
rows = []
for name, keep in [("v2: five sleeves", list(W)), ("v1: deployed four", ["RM", "QVC", "TXT", "REC"])] + \
        [(f"v2 without {d}", [k for k in W if k != d]) for d in ["RM", "QVC", "TXT", "REC"]]:
    mult = mults(keep)[0].round(3).to_dict()
    Wb = wblend(mult)
    net, st = xs_backtest(Wb, ret.reindex(columns=Wb.columns), cost_bps=5.0)
    r = splits_row(net, st); r.update({"blend": name, "avg_gross": st["AvgGross"], "max_gross": Wb.abs().sum(axis=1).max(),
                                       "oos_vol": net.loc["2018":].std() * np.sqrt(252), "avg_net": st["AvgNet"]})
    rows.append(r)
    net.to_frame("net").to_parquet(os.path.join(HERE, f"nets_v2_{name.split(':')[0].replace(' ', '_')}.parquet"))
    if name.startswith("v2:"):
        for c in (2.0, 10.0):
            n2, s2 = xs_backtest(Wb, ret.reindex(columns=Wb.columns), cost_bps=c)
            print(f"v2 @ {c} bp:", {a: round(v, 3) for a, v in splits_row(n2, s2).items()})
        yr = net.groupby(net.index.year).apply(lambda x: x.mean() / x.std() * np.sqrt(252)).round(2)
        print("v2 yearly Sharpe:", yr.to_dict())
        dd = (1 + net).cumprod(); print("v2 max DD %.3f, CAGR %.3f" % ((dd / dd.cummax() - 1).min(), st["CAGR"]))
        print("v2 latest gross %.2f names %d" % (Wb.iloc[-1].abs().sum(), (Wb.iloc[-1] != 0).sum()))
        Wb.iloc[-300:].to_parquet(os.path.join(HERE, "weights_v2_tail.parquet"))
d = pd.DataFrame(rows).set_index("blend")
pd.set_option("display.width", 220)
print("\nweight-level blends, 5 bp:"); print(d.round(3).to_string())
d.round(4).to_csv(os.path.join(HERE, "calibrate_results.csv"))
print("\nsleeve corr FULL:"); print(N.corr().round(2).to_string()); print("OOS:"); print(N.loc["2018":].corr().round(2).to_string())
