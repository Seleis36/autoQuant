"""Re-framing: the weekend move does NOT reverse; does it continue for the first hours after the
CME reopen (Sun 22/23 UTC = Mon Asia morning)? Control: the same 49h-window -> next-6h slope at
the same clock hour on Tue/Wed/Thu, and the slope at other Sunday hours."""
import numpy as np
import pandas as pd
from common import CME_247, CME_ETH, IS_END, OOS_START, ek, lookup, price_at, weekends
from exp01_event_study import build, eras, slope

for sym in ("ETHUSDT", "BTCUSDT"):
    p = price_at(sym)
    lp = np.log(p).resample("1h").last()
    rows = []
    for wd in (0, 1, 2, 3, 4, 5, 6):
        for hr in (23,):
            ends = lp.index[(lp.index.weekday == wd) & (lp.index.hour == hr)]
            W = lp.reindex(ends).to_numpy() - lp.reindex(ends - pd.Timedelta(hours=49)).to_numpy()
            f6 = lp.reindex(ends + pd.Timedelta(hours=6)).to_numpy() - lp.reindex(ends).to_numpy()
            d = pd.DataFrame({"W": W, "f6h": f6}, index=ends)
            r = {"wd": wd, "hr": hr}
            for name, dd in eras(d).items():
                if name.startswith("24/7"):
                    continue
                b, t, n = slope(dd, "f6h")
                r[name] = f"{b:+.3f} ({t:+.1f})"
            rows.append(r)
    print(f"\n{sym}: slope of next-6h return on trailing-49h return, windows ending at 23:00 UTC by weekday (6=Sun)")
    print(pd.DataFrame(rows).to_string(index=False))
