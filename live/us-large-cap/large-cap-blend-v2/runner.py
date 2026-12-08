"""
Live (paper) runner for `us-large-cap/large-cap-blend-v2` -- the four large-cap-sleeve-blend
sleeves (residual momentum, PIT fundamental quality, 10-K/10-Q text similarity, short
post-inclusion reversal) plus SEAS, the earnings-month same-calendar-month seasonal sleeve,
summed at fixed IS-vol multipliers (RM 0.418 / QVC 2.266 / TXT 2.436 / REC 1.107 / SEAS 0.752).

Spec:   alphas/us-large-cap/large-cap-blend-v2/spec.md
Signal: code/us-large-cap/large-cap-blend-v2/strategy.py :: blend_weights(panel_inputs())
        (imported with its spec defaults, not restated)

This is a copy of live/us-large-cap/large-cap-sleeve-blend/runner.py (same bar, pricing,
data refresh and open-universe broker; see that docstring) with four changes:
  * the signal is the v2 blend (loaded by path through modload, so it cannot pick up v1's
    `strategy.py` from sys.path);
  * max_gross = 6.4 (spec: validated maximum 6.39);
  * two new inputs, refreshed by the research's own fetchers:
      - data/SP500_close_pre2010.parquet is static; fetch_pre2010.py builds it if missing
        (the trading desk does not receive this host's data/);
      - data/SP500_earnings_dates.parquet: fetch_earnings.py adds any member missing from the
        file once per traded bar, and every EARNINGS_FULL_EVERY_D days every current member
        and held name is re-fetched with the same fetch_one() and its rows replaced
        (fetch_earnings.py alone never refreshes a ticker it already has). The runner refuses
        to trade if the file is older than MAX_EARNINGS_AGE_DAYS (spec: refresh at least
        quarterly);
  * every fetcher subprocess holds an flock on data/us-large-cap-live/.fetch.lock, and the
    daemon wakes at 00:40:20 UTC, 40 min after the v1 daemon, which runs the same fetchers on
    the same files. The spec says v2 REPLACES v1: running both as sim books is harmless
    (separate ledgers), but the operator should retire v1 once v2 has a track.

Cost. 5 bp per side all-in on sum|dw| (spec). fee_bps=5, slippage_bps=0. Research ladder:
2 bp -> 1.36 / 0.99 OOS, 5 bp -> 1.25 / 0.90, 10 bp -> 1.06 / 0.74.
"""
import json
import logging
import os
import shutil
import subprocess
import sys
import fcntl
import tempfile
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UL = os.path.join(REPO, "code", "us-large-cap")
SHARED = os.path.join(UL, "shared")
LIVE_UNIVERSE = os.path.join(REPO, "data", "us-large-cap-live")
EDGAR = os.path.join(REPO, "data", "SP500_edgar")
os.environ.setdefault("AQ_XBRL_RAW", os.path.join(EDGAR, "companyfacts"))
os.environ.setdefault("AQ_FILING_TMP", os.path.join(EDGAR, "filing_sim"))

sys.path.insert(0, os.path.join(REPO, "harness"))
sys.path.insert(0, os.path.join(REPO, "code", "shared"))
sys.path.insert(0, SHARED)
sys.path.insert(0, os.path.join(UL, "quality-value-composite"))

log = logging.getLogger(__name__)

NAME = "us-large-cap/large-cap-blend-v2"
SCHEDULE = "1d"
OFFSET_S = 2420.0                  # 00:40:20 UTC -- after the NYSE close, 40 min after v1
# This strategy's own book (sim, uncapped). See live_lib.allocate().
CAPITAL_USDT = 2_500.0
# Research cost: 5 bp per side, all-in, on sum|dw| (spec "Cost assumed").
FEE_BPS = 5.0
SLIPPAGE_BPS = 0.0
MAX_GROSS = 6.4                    # validated maximum gross 6.39 (spec)
# A $2,500 book spread over ~500 names holds ~$20 a leg; the harness default of skipping
# trades under $1 would ignore most daily hedge re-sizes. 5 cents is 0.2 bp of capital.
MIN_TRADE_USD = 0.05
CLOCK = "SPY"                      # session clock only; never traded
COVERAGE = 0.98                    # share of current members that must have printed the bar
UNIVERSE_FILES = ("sp500_current_raw.csv", "sp500_changes_raw.csv", "sp500_ticker_start_end.csv")
MEMBERSHIP_EVERY_S = 6 * 3600
PRICES_EVERY_S = 20 * 60
FETCH_TIMEOUT_S = {"actions": 30 * 60, "xbrl": 60 * 60, "filings": 90 * 60, "changes": 5 * 60,
                   "earnings": 30 * 60, "earnings_full": 90 * 60, "pre2010": 60 * 60}
MAX_EDGAR_AGE_DAYS = 7             # refuse to trade on fundamentals/filings older than this
EARNINGS_FULL_EVERY_D = 30         # full earnings-date re-fetch cadence
MAX_EARNINGS_AGE_DAYS = 92         # spec: earnings dates refreshed at least quarterly
PRE2010 = os.path.join(REPO, "data", "SP500_close_pre2010.parquet")
EARNINGS = os.path.join(REPO, "data", "SP500_earnings_dates.parquet")
FETCH_LOCK = os.path.join(LIVE_UNIVERSE, ".fetch.lock")
# The full-history panel peaks at ~2.3 GB. It is built in a child process (`--weights`) so
# the daemon gets the memory back when the child exits, and under a lock shared with the v1
# runner so the two panels are never in memory at the same time on the 3.8 GB desk.
COMPUTE_LOCK = os.path.join(LIVE_UNIVERSE, ".compute.lock")
WEIGHTS_TIMEOUT_S = 60 * 60
NY = ZoneInfo("America/New_York")


# --------------------------------------------------------------------------- data location

def _seed_live_universe():
    """First run: start the live membership copy from the research's tracked files."""
    os.makedirs(LIVE_UNIVERSE, exist_ok=True)
    for f in UNIVERSE_FILES:
        dst = os.path.join(LIVE_UNIVERSE, f)
        if not os.path.exists(dst):
            shutil.copy2(os.path.join(SHARED, f), dst)
    for env, tmp in (("AQ_XBRL_RAW", "/tmp/sec_companyfacts"), ("AQ_FILING_TMP", "/tmp/filing_sim")):
        dst = os.environ[env]
        if not os.path.isdir(dst):
            if os.path.isdir(tmp):
                shutil.copytree(tmp, dst)
            else:
                os.makedirs(dst, exist_ok=True)


def _point_at_live_universe():
    """Make the research modules read (never write) the live membership copy."""
    import universe
    universe.HERE = LIVE_UNIVERSE
    try:
        import fetch_xbrl
        fetch_xbrl.HERE = LIVE_UNIVERSE
    except ImportError:
        pass


_seed_live_universe()
_point_at_live_universe()

from live_lib import MarketData, daily_cache_path  # noqa: E402
from portfolio import PortfolioRunner, SimPortfolioBroker  # noqa: E402
import universe  # noqa: E402
from modload import load  # noqa: E402
blend = load(os.path.join(UL, "large-cap-blend-v2", "strategy.py"))   # v2 blend_weights / panel_inputs

# REC reads the changes table through a default argument bound at import time.
blend._v1._rec.load_changes.__defaults__ = (os.path.join(LIVE_UNIVERSE, "sp500_changes_raw.csv"),)

md = MarketData(source="public")   # used only for the SPY clock in the shared daily cache


# --------------------------------------------------------------------------- fetchers

def _run_fetcher(which: str):
    """`runner.py --fetch <which>`: one research fetcher, pointed at the live universe."""
    if which == "changes":
        import fetch_sp500_changes as m
        sys.argv = ["fetch_sp500_changes.py", "--out-dir", LIVE_UNIVERSE]
    elif which == "prices":
        import fetch_universe as m
        sys.argv = ["fetch_universe.py", os.path.join(LIVE_UNIVERSE, "refresh_tickers.txt"), "--refresh"]
    elif which == "actions":
        import fetch_actions as m
        sys.argv = ["fetch_actions.py"]
    elif which == "xbrl":
        import fetch_xbrl as m
        sys.argv = ["fetch_xbrl.py", "--refresh"]
    elif which == "filings":
        import fetch_filing_text as m
        sys.argv = ["fetch_filing_text.py", "--update", "--workers", "10"]
    elif which == "pre2010":
        import fetch_pre2010 as m
        sys.argv = ["fetch_pre2010.py"]
    elif which == "earnings":
        import fetch_earnings as m
        sys.argv = ["fetch_earnings.py", os.path.join(LIVE_UNIVERSE, "earnings_tickers.txt")]
    elif which == "earnings_full":
        _point_at_live_universe()
        _earnings_full()
        return
    else:
        raise SystemExit(f"unknown fetcher {which!r}")
    _point_at_live_universe()
    m.main()


def _earnings_full():
    """Re-fetch every listed ticker with fetch_earnings.fetch_one and replace its rows."""
    import fetch_earnings as fe
    from research_lib import _atomic_parquet
    with open(os.path.join(LIVE_UNIVERSE, "earnings_tickers.txt")) as fh:
        tickers = sorted({l.strip() for l in fh if l.strip()})
    old = pd.read_parquet(fe.OUT) if os.path.exists(fe.OUT) else pd.DataFrame()
    fresh = []
    for t in tickers:
        r = fe.fetch_one(t)
        if r is not None and len(r):
            fresh.append(r)
        time.sleep(0.3)
    if not fresh:
        raise SystemExit("earnings_full: nothing fetched")
    new = pd.concat(fresh, ignore_index=True)
    keep = old[~old.ticker.isin(set(new.ticker))] if len(old) else old
    out = pd.concat([keep, new], ignore_index=True) if len(keep) else new
    _atomic_parquet(out, fe.OUT)
    print(f"earnings_full: {new.ticker.nunique()}/{len(tickers)} tickers re-fetched, {len(out)} rows")


def _fetch(which: str) -> bool:
    t0 = time.time()
    lock = open(FETCH_LOCK, "a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)       # serialise with our own and any other locking fetcher
        r = subprocess.run([sys.executable, os.path.abspath(__file__), "--fetch", which],
                           capture_output=True, text=True,
                           timeout=FETCH_TIMEOUT_S.get(which, 30 * 60))
    except subprocess.TimeoutExpired:
        log.warning("fetch %s timed out after %.0fs", which, time.time() - t0)
        return False
    finally:
        lock.close()
    tail = " | ".join((r.stdout or "").strip().splitlines()[-2:])
    if r.returncode != 0:
        log.warning("fetch %s failed (rc %d, %.0fs): %s", which, r.returncode, time.time() - t0,
                    (r.stderr or "").strip().splitlines()[-1:] or tail)
        return False
    log.info("fetch %s ok (%.0fs): %s", which, time.time() - t0, tail)
    return True


# --------------------------------------------------------------------------- the bar

_state = {"membership_t": 0.0, "prices_t": 0.0, "bar": None, "bar_t": 0.0, "edgar_bar": None,
          "trade_bar": None}
_last_bar_memo = {}                # ticker -> (file mtime, last bar)


def _last_bar(ticker):
    p = daily_cache_path(ticker)
    if not os.path.exists(p):
        return None
    mt = os.path.getmtime(p)
    hit = _last_bar_memo.get(ticker)
    if hit and hit[0] == mt:
        return hit[1]
    idx = pd.read_parquet(p, columns=["Close"]).dropna().index
    lb = pd.Timestamp(idx[-1]).tz_localize(None).normalize() if len(idx) else None
    _last_bar_memo[ticker] = (mt, lb)
    return lb


def _members_at(day):
    d = universe.load_spans()
    live = (d.start_date <= day) & (d.end_date.isna() | (d.end_date > day))
    return sorted(set(d.ticker[live]))


def _in_session(now_ny):
    return now_ny.weekday() < 5 and 9 <= now_ny.hour < 17


def _held():
    try:
        with open(os.path.join(HERE, "ledger.json")) as fh:
            return [s for s, q in json.load(fh).get("positions", {}).items() if q]
    except Exception:  # noqa: BLE001 - no ledger yet
        return []


def _refresh(now_ny, clock):
    """Membership every 6 h; prices for every name that has not printed the clock bar."""
    t = time.time()
    if t - _state["membership_t"] > MEMBERSHIP_EVERY_S:
        _fetch("changes")          # a failure keeps yesterday's table; logged
        _state["membership_t"] = t
    if t - _state["prices_t"] < PRICES_EVERY_S:
        return
    _state["prices_t"] = t
    alive = []
    for tk in universe.all_tickers_since("2010-01-01"):
        lb = _last_bar(tk)
        if lb is not None and (clock - lb).days <= 10:
            alive.append(tk)
    want = sorted(set(_members_at(clock)) | set(_held()) | set(alive))
    stale = [tk for tk in want if (_last_bar(tk) or pd.Timestamp(0)) < clock]
    if stale:
        with open(os.path.join(LIVE_UNIVERSE, "refresh_tickers.txt"), "w") as fh:
            fh.write("\n".join(stale))
        log.info("refreshing %d of %d price files to %s", len(stale), len(want), clock.date())
        _fetch("prices")


def current_bar(now=None, max_age_s=600.0) -> str:
    """Latest SPY session that >= COVERAGE of that day's members have printed."""
    if _state["bar"] and time.time() - _state["bar_t"] < max_age_s:
        return _state["bar"]
    now_ny = pd.Timestamp(now or datetime.now(timezone.utc)).tz_convert(NY)
    today = now_ny.tz_localize(None).normalize()
    spy = md.daily(CLOCK, cache_hours=0.25) if not _in_session(now_ny) else md.daily(CLOCK, cache_hours=1e9)
    sessions = spy.index.normalize()
    if _in_session(now_ny):
        sessions = sessions[sessions < today]              # today's bar is still forming
    clock = sessions[-1]
    if not _in_session(now_ny):
        _refresh(now_ny, clock)
    for day in sessions[::-1][:5]:
        mem = _members_at(day)
        have = sum(1 for tk in mem if (_last_bar(tk) or pd.Timestamp(0)) >= day)
        cov = have / max(len(mem), 1)
        if cov >= COVERAGE:
            if day < clock:
                log.info("bar %s: only %.1f%% of members printed %s yet; holding at %s",
                         clock.date(), 100 * cov, clock.date(), day.date())
            _state.update(bar=day.date().isoformat(), bar_t=time.time())
            return _state["bar"]
        log.info("coverage %s: %d/%d members (%.1f%%)", day.date(), have, len(mem), 100 * cov)
    raise RuntimeError(f"no session in the last 5 has {COVERAGE:.0%} member coverage -- "
                       f"price refresh broken?")


class LargeCapBook(SimPortfolioBroker):
    """SimPortfolioBroker over an open S&P 500 universe, clocked by member coverage.

    `bar_key` and `prices` are the only overrides: the bar is `current_bar()`, and every
    leg is marked at its cached close ON that bar (or its last close before it, for a
    halted or acquired name) -- the same close the weights were computed from.
    """

    def bar_key(self):
        return current_bar()

    def prices(self):
        # The bar the weights were computed on, not whatever the clock says a few
        # minutes later after the EDGAR refresh.
        bar = pd.Timestamp(_state["trade_bar"] or current_bar())
        memo = getattr(self, "_px_memo", None)
        if memo is None or memo[0] != bar:
            memo = self._px_memo = (bar, {})
        out = {}
        for s in self.symbols:
            if s not in memo[1]:
                p = daily_cache_path(s)
                if not os.path.exists(p):
                    raise RuntimeError(f"no cached prices for {s}")
                c = pd.read_parquet(p, columns=["Close"])["Close"].dropna()
                c.index = pd.to_datetime(c.index).tz_localize(None)
                c = c.loc[:bar]
                if c.empty or not c.iloc[-1] > 0:
                    raise RuntimeError(f"{s}: no positive close on or before {bar.date()}")
                memo[1][s] = float(c.iloc[-1])
            out[s] = memo[1][s]
        return out


# --------------------------------------------------------------------------- the signal

def _refresh_edgar(bar):
    """Splits/dividends and both EDGAR stores, once per traded bar (spec: before each close)."""
    if _state["edgar_bar"] == bar:
        return
    for which in ("actions", "xbrl", "filings"):
        _fetch(which)                                  # a failure is logged; age checked below
    _state["edgar_bar"] = bar
    for f in ("SP500_xbrl_facts.parquet", "SP500_filing_similarity.parquet", "SP500_actions.parquet"):
        p = os.path.join(REPO, "data", f)
        age = (time.time() - os.path.getmtime(p)) / 86400
        if age > MAX_EDGAR_AGE_DAYS:
            raise RuntimeError(f"{f} is {age:.1f} days old -- its fetcher has been failing")
    _refresh_seas_inputs()


def _refresh_seas_inputs():
    """SEAS inputs: static pre-2010 closes (build once) and earnings dates (missing names
    every traded bar, everyone every EARNINGS_FULL_EVERY_D days)."""
    if not os.path.exists(PRE2010):
        _fetch("pre2010")
    want = sorted(set(_members_at(pd.Timestamp.now().normalize())) | set(_held()))
    with open(os.path.join(LIVE_UNIVERSE, "earnings_tickers.txt"), "w") as fh:
        fh.write("\n".join(want))
    age = (time.time() - os.path.getmtime(EARNINGS)) / 86400 if os.path.exists(EARNINGS) else 1e9
    _fetch("earnings_full" if age > EARNINGS_FULL_EVERY_D else "earnings")
    age = (time.time() - os.path.getmtime(EARNINGS)) / 86400 if os.path.exists(EARNINGS) else 1e9
    if age > MAX_EARNINGS_AGE_DAYS:
        raise RuntimeError(f"SP500_earnings_dates.parquet is {age:.1f} days old -- its refresh is failing")


def _weights_row(bar_iso: str, out_path: str):
    """`runner.py --weights <bar> <out.json>`: the blend row for `bar`, non-zero weights only."""
    bar = pd.Timestamp(bar_iso)
    X = blend.panel_inputs()
    def _cut(k, v):
        if k == "sector":
            return v
        if k == "earnings":                      # long table (RangeIndex): cut by announcement date
            return v[pd.to_datetime(v["date"]) <= bar]
        return v.loc[:bar]
    X = {k: _cut(k, v) for k, v in X.items()}
    if X["close"].index[-1] != bar:
        raise SystemExit(f"panel ends {X['close'].index[-1].date()}, expected {bar.date()}")
    W = blend.blend_weights(X)
    row = W.loc[bar]
    if row.isna().any():
        raise SystemExit(f"NaN weights on {bar.date()}: {row[row.isna()].index.tolist()[:10]}")
    with open(out_path, "w") as fh:
        json.dump({t: float(v) for t, v in row.items() if v != 0.0}, fh)


def _blend_row(bar) -> dict:
    """Run `_weights_row` in a child process (see COMPUTE_LOCK) and return its weights."""
    t0 = time.time()
    fd, out_path = tempfile.mkstemp(prefix="lc-weights-", suffix=".json")
    os.close(fd)
    lock = open(COMPUTE_LOCK, "a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        waited = time.time() - t0
        try:
            r = subprocess.run([sys.executable, os.path.abspath(__file__), "--weights",
                                bar.date().isoformat(), out_path],
                               capture_output=True, text=True, timeout=WEIGHTS_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"weights for {bar.date()} timed out after {WEIGHTS_TIMEOUT_S}s")
        if r.returncode != 0:
            err = (r.stderr or "").strip().splitlines()
            log.warning("weights child stderr:\n%s", "\n".join(err[-20:]))
            raise RuntimeError(f"weights for {bar.date()} failed (rc {r.returncode}): "
                               f"{err[-1] if err else 'no stderr'}")
        with open(out_path) as fh:
            row = json.load(fh)
    finally:
        lock.close()
        try:
            os.unlink(out_path)
        except OSError:
            pass
    log.info("weights for %s computed in a child process (%.0fs, %.0fs waiting for the lock)",
             bar.date(), time.time() - t0 - waited, waited)
    return row


def compute_weights(now):
    """Target weights to hold from the `bar` close to the next, per spec.md."""
    bar = pd.Timestamp(current_bar(now))
    _state["trade_bar"] = bar.date().isoformat()
    now_ny = pd.Timestamp(now).tz_convert(NY).tz_localize(None)
    if (now_ny.normalize() - bar).days > 6:
        raise RuntimeError(f"bar {bar.date()} is stale -- data feed down?")
    if not _in_session(pd.Timestamp(now).tz_convert(NY)):
        _refresh_edgar(bar.date().isoformat())

    out = _blend_row(bar)
    for t in BOOK.symbols:                       # close anything the book holds but the row drops
        out.setdefault(t, 0.0)
    log.info("bar %s: %d names, gross %.2f, net %+.3f", bar.date(), sum(1 for v in out.values() if v),
             sum(abs(v) for v in out.values()), sum(out.values()))
    return out


def _initial_symbols():
    # A member without a price file is not in the research panel either (e.g. FI: the
    # FISV->FI alias points at a ticker yfinance no longer carries), so it can never get
    # a weight; leaving it out keeps `prices()` from failing on it.
    day = pd.Timestamp.now().normalize()
    mem = [t for t in _members_at(day) if os.path.exists(daily_cache_path(t))]
    return sorted(set(mem) | set(_held()))


if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[1] == "--fetch":
    _run_fetcher(sys.argv[2])
    sys.exit(0)

if __name__ == "__main__" and len(sys.argv) > 3 and sys.argv[1] == "--weights":
    _weights_row(sys.argv[2], sys.argv[3])
    sys.exit(0)

SYMBOLS = _initial_symbols()
BOOK = LargeCapBook(SYMBOLS, capital_usdt=CAPITAL_USDT, max_gross=MAX_GROSS, allow_short=True,
                    fee_bps=FEE_BPS, slippage_bps=SLIPPAGE_BPS, min_trade_usd=MIN_TRADE_USD,
                    open_universe=True)

if __name__ == "__main__":
    PortfolioRunner(
        name=NAME,
        symbols=SYMBOLS,
        schedule=SCHEDULE,
        compute_weights=compute_weights,
        broker=BOOK,
        offset_s=OFFSET_S,
    ).cli()
