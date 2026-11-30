# Volume-conditioned daily reversal in G10 FX — Failed

**Asset class:** `fx-majors` · **Short name:** `volume-conditioned-reversal` · **Date:** 2026-11-30
**Status:** **Failed.** The pre-registered primary (fade a currency's daily move only when
it came on abnormally low volume) loses: **−0.72 full / −0.65 IS / −0.84 OOS** net, and
**−0.16 gross**, so the conditioning makes the reversal *weaker*, not stronger. The
pooled regression has the published sign in 2010-19 (interaction t = +2.6) and the
opposite sign in 2020-25 (t = −2.6). Every daily book is cost-bound: the best gross
Sharpe is 0.72 at 360-510×/yr turnover, against measured spreads of 0.2-1 bp
(majors) and about 3 bp (NOK, SEK).

## Idea

Cespa, Gargano, Riddiough & Sarno ("Foreign Exchange Volume", RFS 2022), with theory from
Campbell, Grossman & Wang (1993) and Llorente, Michaely, Saar & Wang (2002). Daily
currency returns partially reverse when they come on abnormally low volume, because those
are liquidity or inventory moves the dealer is paid to warehouse. They reverse less, or
continue, on high volume, which signals informed trading. The calendar-flow screen found
an unconditional 1-day cross-sectional reversal at gross 0.48 that a flat 2 bp cost
killed. Measured costs are 5-10× lower, and volume conditioning should concentrate the
bets.

## Data: a new daily store with volume and measured spreads

CLS volume is not free. The proxy is **Dukascopy's own ECN volume**.

* New fetcher `code/fx-majors/shared/fetch_duka_daily.py` pulls one file per pair, side
  and year (`{SYM}/{YYYY}/{BID|ASK}_candles_day_1.bi5`, 288 requests for 9 pairs ×
  2010-25) into `data/<SYM>_duka_1d.parquet`. The pairs are EURUSD GBPUSD USDJPY AUDUSD
  USDCAD USDCHF NZDUSD USDNOK USDSEK. The current year is rebuilt from monthly hourly
  files. At the time of this run, the 2026 months were still downloading (the feed gives
  3-15 files/min), so the sample is **2010-03 → 2025-12** and OOS = 2020-2025.
* `on_fx_rows` maps UTC-day candles onto `=X` rows. Row R is the 00:00 UTC print; the
  Monday row spans Friday, Saturday and Sunday, and its volume is summed. Per row it
  gives the mid, the volume, and the **half-spread measured at that print that day**.
  Costs here are charged at that day's spread, not a yearly median.
* **Data finding: Yahoo `=X` before 2010-08 is not the 00:00 UTC quote.** EURUSD=X and
  USDJPY=X monthly return correlations with the Dukascopy 00:00 UTC mid are about 0 from
  Jan to Jul 2010, with no lag fixing it. They are 0.90-0.96 in Aug-Oct 2010 and
  0.98-1.00 afterwards. This matters for daily signals; slow strategies are unaffected.
  It is recorded in `code/shared/DATA.md`. The primary here is therefore backtested on
  the Dukascopy mid and cross-checked on `=X` from 2010-08 (return correlation of the two
  P&L series 0.99).
* Abnormal volume is mostly market-wide: the average cross-currency correlation of AV is
  0.79. A cross-sectionally demeaned AV variant was therefore declared.

## Setup (`01_screen.py`, fixed before the first run)

z = row return / EWMA-60 vol (to the previous row). AV = log V − mean log V over the
previous 20 rows. Signals are demeaned across currencies (USD-neutral), sum|w| = 1, and
scaled to 5 % vol.

* **C0** (control): −z, i.e. unconditional reversal.
* **V1** (primary): −z only where AV < 0.
* **V2**: z × clip(AV/sd, ±2), fading on low volume and following on high volume.
* **V3**: walk-forward pooled regression b·z + c·z·AV, refit monthly on all prior rows.

Each signal is run re-set every row (raw) and EWMA-3 smoothed, on G7 and G9 (+NOK, SEK).
The primary is also run with weekday-adjusted AV, cross-sectionally demeaned AV, and
lagged one extra row as a latency check. That makes 19 configurations.

## Results

### Pooled regression: next-row z on z, z·AV, AV (date-demeaned, SE clustered by date)

| Universe | Period | b (z) | t | c (z·AV) | t | d (AV) | t |
|---|---|---:|---:|---:|---:|---:|---:|
| G7 | 2010-19 | −0.020 | −1.70 | +0.024 | **+2.63** | −0.015 | −0.90 |
| G7 | 2020-25 | +0.004 | 0.22 | −0.041 | **−2.58** | +0.054 | 2.95 |
| G9 | 2010-19 | −0.029 | −2.81 | +0.020 | +2.63 | −0.012 | −0.92 |
| G9 | 2020-25 | −0.013 | −0.84 | −0.026 | −1.86 | +0.031 | 2.19 |

The published pattern (b < 0, c > 0) holds in 2010-19 and flips in 2020-25. Even where it
holds, the predicted next-day move is about 2 % of a daily σ.

### Books (net at the measured spread of each print; Gross = before costs)

| Spec | Full | IS | OOS | t | Turn/yr | Cost bp/yr | Gross |
|---|---:|---:|---:|---:|---:|---:|---:|
| C0 raw G7 | −0.29 | −0.35 | −0.19 | −1.20 | 465 | 266 | 0.25 |
| C0 sm3 G7 | −0.06 | −0.05 | −0.06 | −0.25 | 333 | 190 | 0.32 |
| **V1 raw G7 (primary)** | **−0.72** | −0.65 | −0.84 | −2.88 | 484 | 282 | **−0.16** |
| V1 sm3 G7 | −0.40 | −0.25 | −0.67 | −1.63 | 349 | 203 | 0.00 |
| V2 raw / sm3 G7 | −0.54 / −0.52 | −0.23 / −0.17 | −1.04 / −1.07 | | 478 / 338 | | 0.01 / −0.13 |
| V3 raw / sm3 G7 | −0.42 / −0.30 | −0.16 / 0.05 | −0.80 / −0.81 | | 465 / 335 | | 0.12 / 0.09 |
| V1 G7, weekday-adjusted AV | −0.51 | −0.33 | −0.80 | | 489 | | 0.04 |
| V1 G7, AV demeaned across ccys | −0.40 | −0.54 | −0.19 | | 534 | | 0.24 |
| V1 G7, lagged one row | −0.35 | −0.15 | −0.66 | | 474 | | 0.22 |
| C0 raw / sm3 G9 | −0.52 / −0.14 | −0.28 / 0.17 | −0.88 / −0.62 | | 500 / 356 | 577 / 404 | 0.64 / 0.66 |
| V1 raw / sm3 G9 | −1.16 / −0.70 | | | | 513 / 370 | 618 / 447 | 0.08 / 0.19 |
| V2 raw / sm3 G9 | −1.20 / −0.90 | | | | | | 0.01 / −0.05 |
| V3 raw / sm3 G9 | −0.57 / −0.23 | −0.11 / 0.21 | −1.24 / −0.83 | | 500 / 356 | 577 / 408 | 0.63 / 0.63 |

Primary on `=X` from 2010-08 (ticker space, frozen measured cost table): −0.70 / −0.64 /
−0.78. That agrees with the Dukascopy-mid backtest.

### Re-framings (`02_reframe.py`, 4 configurations, declared after 01)

| Spec | Full | IS | OOS | t | Turn/yr | Cost bp/yr | Gross |
|---|---:|---:|---:|---:|---:|---:|---:|
| R1 fade only after a spread shock (half-spread above its 20-row mean), raw | 0.08 | 0.14 | −0.00 | 0.35 | 509 | 306 | **0.69** |
| R1 spread shock, EWMA-3 | 0.28 | 0.50 | −0.04 | 1.22 | 359 | 217 | **0.72** |
| R2 C0, EWMA-10 (about a 2-week horizon) | 0.11 | 0.10 | 0.12 | 0.49 | 166 | 97 | 0.33 |
| R2 V3, EWMA-10 | −0.07 | 0.34 | −0.70 | −0.30 | 158 | 88 | 0.15 |

Liquidity shocks, not volume, are where the daily reversal lives: gross 0.7, roughly
three times the unconditional reversal. That fits the inventory story. But the condition
selects exactly the prints where the spread is widest, so the trade pays the most when
it has the most to earn, and OOS is flat net.

## Why it fails

* The volume effect is unstable in sign across the two halves of the sample. With a
  single ECN's volume as the proxy, it is not the CLS effect the paper measured.
* Every daily-horizon book is cost-bound. The break-even cost for the best G7 books is
  about 0.5 bp per side. The measured average across the majors is about 0.55 bp, about
  3 bp for NOK/SEK, and higher on the days the spread-shock condition picks.
* Slowing the book to cut costs (EWMA-10) also removes most of the 1-day effect.

## Variants tried

19 (01) + 4 (02) = **23 configurations**. The best net result is 0.28 full / −0.04 OOS.
Nothing is deployable.

## Files

* `code/fx-majors/volume-conditioned-reversal/panel.py` (G9 panel on `=X` rows: returns,
  volume, measured half-spread), `01_screen.py`, `02_reframe.py`, and CSV/parquet outputs.
* Shared: `code/fx-majors/shared/fetch_duka_daily.py` (daily bid/ask/volume candles,
  9 pairs, `on_fx_rows`). Caches: `data/<SYM>_duka_1d.parquet`, raw `data/_duka_1d_raw/`.
* No alpha spec.
