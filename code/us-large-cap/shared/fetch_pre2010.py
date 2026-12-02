"""Pre-2010 adjusted daily closes for every priced S&P 500 panel name (for long-lookback signals
such as same-calendar-month return seasonality).

    python code/us-large-cap/shared/fetch_pre2010.py

Output: data/SP500_close_pre2010.parquet -- wide adjusted Close, 1990-01-02 .. 2010-01-08
(overlaps the daily cache's first week so the two can be chained on returns, never on levels:
the adjustment base differs by download date). Same recycled-ticker caveat as the panel: a
symbol's pre-2010 history can belong to another company; use returns only inside membership.
"""
import os, sys
import pandas as pd
import yfinance as yf
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "shared")); sys.path.insert(0, HERE)
from research_lib import DATA_DIR, _atomic_parquet, daily_cache_path
from universe import all_tickers_since

OUT = os.path.join(DATA_DIR, "SP500_close_pre2010.parquet")


def main():
    tickers = [t for t in all_tickers_since("2010-01-01") if os.path.exists(daily_cache_path(t))]
    cols = {}
    for i in range(0, len(tickers), 40):
        chunk = tickers[i:i + 40]
        d = yf.download(chunk, start="1990-01-01", end="2010-01-09", auto_adjust=True,
                        group_by="ticker", progress=False, threads=True)
        for t in chunk:
            if t in d.columns.get_level_values(0):
                s = d[t]["Close"].dropna()
                if len(s):
                    cols[t] = s
        print(i + len(chunk), "/", len(tickers), len(cols), flush=True)
    W = pd.DataFrame(cols).sort_index()
    W.index = pd.to_datetime(W.index).tz_localize(None)
    _atomic_parquet(W, OUT)
    print(W.shape, "->", OUT)


if __name__ == "__main__":
    main()
