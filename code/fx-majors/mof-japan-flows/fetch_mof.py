"""Japan MoF "International Transactions in Securities" -- weekly, designated major
investors (banks, securities firms, life insurers, investment-trust managers), 2005+.
Source: https://www.mof.go.jp/policy/international_policy/reference/itn_transactions_in_securities/week.csv
(Shift-JIS, 100 million yen). Cached as data/MOF_JP_portfolio_flows_w.parquet.

Rows are Sunday-Saturday weeks ("2026．11．15〜11．21"). Index = the SATURDAY ending
the week. Release: the fourth business day of the following week (Thursday 08:50 JST =
Wednesday 23:50 UTC), later in Japanese holiday weeks -> callers use a week only from the
=X row of the Monday 9 days after its Saturday (`avail_days=9`).

Columns (net = acquisition - disposition, 100m JPY):
  out_eq, out_ltd, out_std   Japanese residents' net purchases of foreign equity /
                             long-term debt / short-term debt  (outflow when > 0)
  in_eq, in_ltd, in_std      non-residents' net purchases of Japanese equity / LT debt / ST debt
"""
import io
import os
import re
import sys
import urllib.request

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "shared"))
from research_lib import DATA_DIR, _atomic_parquet  # noqa: E402

URL = "https://www.mof.go.jp/policy/international_policy/reference/itn_transactions_in_securities/week.csv"
PATH = os.path.join(DATA_DIR, "MOF_JP_portfolio_flows_w.parquet")
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) research-client"}
COLS = {3: "out_eq", 6: "out_ltd", 10: "out_std", 14: "in_eq", 17: "in_ltd", 21: "in_std"}


def _num(s):
    s = str(s).strip().replace(",", "")
    try:
        return float(s)
    except ValueError:
        return float("nan")


def _week_end(label, prev_year):
    """'2005．1．2〜 1．8' -> Timestamp(2005-01-08). The end date carries no year: it is
    the start year, or the next one when the week straddles New Year."""
    lab = label.replace("．", ".").replace("〜", "~").replace(" ", "").replace("　", "")
    m = re.match(r"(\d{4})\.(\d{1,2})\.(\d{1,2})~(?:(\d{4})\.)?(\d{1,2})\.(\d{1,2})", lab)
    if not m:
        return None
    y, m1, d1, y2, m2, d2 = m.groups()
    y = int(y)
    y2 = int(y2) if y2 else (y + 1 if int(m2) < int(m1) else y)
    return pd.Timestamp(year=y2, month=int(m2), day=int(d2))


def fetch(refresh=False):
    if os.path.exists(PATH) and not refresh:
        return pd.read_parquet(PATH)
    raw = urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=120).read()
    txt = raw.decode("shift_jis", errors="replace")
    df = pd.read_csv(io.StringIO(txt), header=None, dtype=str)
    rows = []
    for _, r in df.iterrows():
        end = _week_end(str(r[0]), None) if isinstance(r[0], str) else None
        if end is None:
            continue
        rows.append({"week_end": end, **{name: _num(r[i]) for i, name in COLS.items()}})
    out = pd.DataFrame(rows).drop_duplicates("week_end", keep="last").set_index("week_end").sort_index()
    _atomic_parquet(out, PATH)
    return out


if __name__ == "__main__":
    d = fetch(refresh=True)
    print(d.index.min(), d.index.max(), len(d))
    print(d.tail(3))
    gaps = d.index.to_series().diff().dt.days.value_counts().head()
    print("gap days:", gaps.to_dict())
