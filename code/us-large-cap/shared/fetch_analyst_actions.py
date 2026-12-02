"""Analyst rating changes and price-target revisions for every priced S&P 500 panel name.

    python code/us-large-cap/shared/fetch_analyst_actions.py [--workers 6] [--refresh]

Output: data/SP500_analyst_actions.parquet, long format, one row per broker action:
    ticker, ts (GradeDate as served, naive), firm, to_grade, from_grade, action
    (up/down/init/main/reit), pt_action (Raises/Lowers/Maintains/Announces/...),
    pt (currentPriceTarget), pt_prior (priorPriceTarget).
Source: yfinance `Ticker.upgrades_downgrades` (Yahoo quoteSummary upgradeDowngradeHistory),
2012+, timestamped to the minute. Point-in-time caveats (see the analyst-revision-drift report):
the history is what Yahoo serves *today* for the symbol (no delisted names; recycled symbols
return the current company, so only use rows inside the panel's membership window), and
price targets are on the share basis of their own date (not split-adjusted).
Without --refresh, tickers already in the file are skipped (resumable).
"""
import os, sys, time, argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd
import yfinance as yf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "shared"))
sys.path.insert(0, HERE)
from research_lib import DATA_DIR, _atomic_parquet, daily_cache_path
from universe import all_tickers_since

OUT = os.path.join(DATA_DIR, "SP500_analyst_actions.parquet")
COLS = {"Firm": "firm", "ToGrade": "to_grade", "FromGrade": "from_grade", "Action": "action",
        "priceTargetAction": "pt_action", "currentPriceTarget": "pt", "priorPriceTarget": "pt_prior"}


def one(t, tries=4):
    for k in range(tries):
        try:
            u = yf.Ticker(t).upgrades_downgrades
            if u is None or len(u) == 0:
                return t, pd.DataFrame()
            u = u.reset_index().rename(columns={"GradeDate": "ts", **COLS})
            u["ts"] = pd.to_datetime(u["ts"])
            if getattr(u["ts"].dt, "tz", None) is not None:
                u["ts"] = u["ts"].dt.tz_localize(None)
            u.insert(0, "ticker", t)
            return t, u
        except Exception as e:  # rate limit / transient
            time.sleep(3 * (k + 1))
    return t, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--tickers", default=None, help="file with one ticker per line")
    a = ap.parse_args()
    if a.tickers:
        tickers = [l.strip() for l in open(a.tickers) if l.strip()]
    else:
        tickers = [t for t in all_tickers_since("2010-01-01") if os.path.exists(daily_cache_path(t))]
    old = pd.read_parquet(OUT) if os.path.exists(OUT) else pd.DataFrame()
    done = set() if (a.refresh or old.empty) else set(old["ticker"].unique())
    todo = [t for t in tickers if t not in done]
    print(len(tickers), "tickers,", len(todo), "to fetch", flush=True)
    frames, failed, empty = [], [], []
    with ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(one, t): t for t in todo}
        for i, f in enumerate(as_completed(futs)):
            t, u = f.result()
            if u is None:
                failed.append(t)
            elif u.empty:
                empty.append(t)
            else:
                frames.append(u)
            if (i + 1) % 50 == 0:
                print(i + 1, "/", len(todo), "rows", sum(len(x) for x in frames), flush=True)
    new = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if not old.empty and not a.refresh:
        new = pd.concat([old, new], ignore_index=True)
    elif not old.empty and a.refresh:
        keep = old[~old["ticker"].isin(new["ticker"].unique())] if not new.empty else old
        new = pd.concat([keep, new], ignore_index=True)
    new = new.drop_duplicates(subset=["ticker", "ts", "firm", "action", "to_grade", "pt"]).sort_values(["ticker", "ts"])
    _atomic_parquet(new.reset_index(drop=True), OUT)
    print(new.shape, new.ticker.nunique(), "tickers ->", OUT)
    print("failed:", failed)
    print("empty:", empty)


if __name__ == "__main__":
    main()
