"""Costed grid for the post-reopen continuation: enter at the CME Sunday reopen (22/23 UTC) in the
direction of the weekend move when |Wz| > theta, hold h hours, 10 bp per side.
Per-trade log returns are booked on the entry date in a daily calendar (zeros elsewhere) so the
Sharpe is comparable with the daily sleeves (ANN 365)."""
import numpy as np
import pandas as pd
from common import CME_247, CME_ETH, IS_END, OOS_START, lookup, price_at, weekends
from exp01_event_study import build

COST = 10e-4
sym = "ETHUSDT"
p = price_at(sym)
lp = np.log(p)
wk = weekends()
df = build(sym)
days = pd.date_range("2017-09-01", lp.index.max().normalize(), freq="D")


def trades(h, theta, mode, cost=COST):
    exitp = lookup(lp, pd.DatetimeIndex(wk["sun_open"] + pd.Timedelta(hours=h))).to_numpy()
    entp = lookup(lp, pd.DatetimeIndex(wk["sun_open"])).to_numpy()
    r = exitp - entp
    side = np.where(df["Wz"] > theta, 1.0, np.where(df["Wz"] < -theta, -1.0, 0.0))
    if mode == "long":
        side = np.where(side > 0, 1.0, 0.0)
    net = side * r - np.abs(side) * 2 * cost
    s = pd.Series(net, index=pd.DatetimeIndex(wk["sun_open"]).normalize()).dropna()
    return s, side


def sharpe(x):
    return x.mean() / x.std() * np.sqrt(365) if x.std() > 0 else np.nan


rows = []
for mode in ("long", "ls"):
    for h in (3, 6, 9, 12, 24):
        for theta in (0.0, 0.5, 1.0):
            s, side = trades(h, theta, mode)
            d = s.reindex(days).fillna(0.0)
            n = int((np.abs(side) > 0).sum())
            rows.append({"mode": mode, "h": h, "theta": theta, "trades/yr": n / (len(days) / 365),
                         "bp/trade": s[s != 0].mean() * 1e4,
                         "Sh_Full": sharpe(d), "Sh_IS": sharpe(d.loc[:IS_END]), "Sh_OOS": sharpe(d.loc[OOS_START:]),
                         "Sh_preCME": sharpe(d.loc[:CME_ETH]), "Sh_CME": sharpe(d.loc[CME_ETH:CME_247]),
                         "Sh_gross": sharpe(trades(h, theta, mode, 0.0)[0].reindex(days).fillna(0))})
out = pd.DataFrame(rows)
pd.set_option("display.width", 200)
print(out.round(2).to_string(index=False))
out.to_csv("exp03_trade_grid.csv", index=False)
print("median Sharpe (full/IS/OOS) long:", out[out["mode"] == "long"][["Sh_Full", "Sh_IS", "Sh_OOS"]].median().round(2).to_dict())
print("median Sharpe (full/IS/OOS) ls:", out[out["mode"] == "ls"][["Sh_Full", "Sh_IS", "Sh_OOS"]].median().round(2).to_dict())
