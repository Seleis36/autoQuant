"""Robustness of the only surviving form (long/short, |Wz|>1, 6h after the reopen):
legs separately, continuous sizing (no threshold), per-trade t, drop-best-3, cost 20 bp,
and the same rule on BTC."""
import numpy as np
import pandas as pd
from common import CME_247, CME_ETH, IS_END, OOS_START, lookup, price_at, weekends
from exp01_event_study import build

wk = weekends()


def run(sym, h=6, theta=1.0, leg="ls", cont=False, cost=10e-4):
    lp = np.log(price_at(sym))
    df = build(sym)
    r = (lookup(lp, pd.DatetimeIndex(wk["sun_open"] + pd.Timedelta(hours=h))).to_numpy()
         - lookup(lp, pd.DatetimeIndex(wk["sun_open"])).to_numpy())
    z = df["Wz"].to_numpy()
    if cont:
        side = np.clip(z, -2, 2) / 2
    else:
        side = np.where(z > theta, 1.0, np.where(z < -theta, -1.0, 0.0))
    if leg == "long":
        side = np.clip(side, 0, None)
    if leg == "short":
        side = np.clip(side, None, 0)
    net = pd.Series(side * r - np.abs(side) * 2 * cost, index=pd.DatetimeIndex(wk["sun_open"]).normalize())
    return net, side


def summ(net, side):
    days = pd.date_range("2017-09-01", "2026-11-27", freq="D")
    d = net.reindex(days).fillna(0.0)
    sh = lambda x: x.mean() / x.std() * np.sqrt(365)
    tr = net[np.abs(side) > 0]
    best3 = tr.nlargest(3).index
    d3 = d.copy(); d3.loc[best3] = 0
    return {"n": len(tr), "bp/tr": tr.mean() * 1e4, "t_tr": tr.mean() / tr.std() * np.sqrt(len(tr)),
            "Full": sh(d), "IS": sh(d.loc[:IS_END]), "OOS": sh(d.loc[OOS_START:]),
            "drop3": sh(d3), "hit": (tr > 0).mean()}


rows = {}
for sym in ("ETHUSDT", "BTCUSDT"):
    for leg in ("ls", "long", "short"):
        rows[(sym, leg, "thr1")] = summ(*run(sym, leg=leg))
    rows[(sym, "ls", "cont")] = summ(*run(sym, cont=True))
    rows[(sym, "ls", "thr1@20bp")] = summ(*run(sym, cost=20e-4))
pd.set_option("display.width", 200)
print(pd.DataFrame(rows).T.round(2).to_string())
