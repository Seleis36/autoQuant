# Japan MoF weekly portfolio flows → JPY — Failed

**Asset class:** `fx-majors` · **Short name:** `mof-japan-flows` · **Date:** 2026-11-30
**Status:** **Failed.** None of the weekly flow measures predicts USDJPY in 2010-26.
All 8 pre-declared USDJPY cells sit between −0.17 and +0.06 full-sample, and the 4
re-framings between −0.22 and +0.09. The one positive cell, JPY against the other seven
G8 currencies (0.26 full, IS = OOS = 0.26, t 1.1), is a best-of-13 that is not
significant.

## Idea

Japan's designated major investors (banks, life insurers, trust banks, investment-trust
managers) move tens of trillions of yen a year across the border. The MoF publishes their
weekly net flows on the fourth business day of the next week. This is the most direct
free measure of portfolio flow in any G10 currency, and the previous fx-majors cycle
listed "MoF weekly flows" as the next positioning or flow source to test. Flows are
persistent and their price impact is slow (Froot & Ramadorai 2005), so the hypothesis is
**flow continuation**: a net portfolio inflow into Japan means the yen appreciates over
the following weeks.

## Data

New fetcher `code/fx-majors/mof-japan-flows/fetch_mof.py` reads
`mof.go.jp/.../itn_transactions_in_securities/week.csv` (Shift-JIS, 100 million yen) into
`data/MOF_JP_portfolio_flows_w.parquet`: 1,142 consecutive Sunday-Saturday weeks,
2005-01-08 → 2026-11-21. The columns are residents' net purchases of foreign equity,
long-term debt and short-term debt (outflows), and non-residents' net purchases of
Japanese equity, LT debt and ST debt (inflows).

**Timing.** Release is Thursday 08:50 JST (Wednesday 23:50 UTC) after the week ends on
Saturday S, later in Japanese holiday weeks. A week is used only from the first `=X` row
on or after Monday S+9 and held one week. Caveat: the CSV holds the latest published
values; whether the MoF revises weekly figures after the fact could not be checked.

## Setup (`01_screen.py`, fixed before running)

Measures and signs:

* F1, net LT inflow = (in_eq + in_ltd) − (out_eq + out_ltd), sign +.
* F2, residents' foreign LT bonds (out_ltd), sign −.
* F3, residents' foreign equity (out_eq, investment trusts/NISA), sign −.
* F4, foreigners' Japanese equity (in_eq), sign +.

Signal: z (156 weeks) of the 1-week or 4-week sum, with weight on JPY = clip(z/2, ±1) ×
5 % / EWMA-60 JPY vol (fixed ex-ante risk). **Primary: F1 4w on USDJPY.** The samples
are `=X` 2010-26 at measured costs and H.10 2006-09.

## Results

| Spec | `=X` full | IS | OOS | t | Turn/yr | H.10 06-09 | ρ COT |
|---|---:|---:|---:|---:|---:|---:|---:|
| **F1 4w (primary)** | **−0.05** | −0.08 | −0.01 | −0.22 | 8 | 0.11 | 0.12 |
| F1 1w | −0.04 | −0.01 | −0.10 | −0.17 | 15 | 0.19 | 0.10 |
| F2 1w / 4w | 0.06 / −0.04 | 0.21 / −0.03 | −0.17 / −0.04 | | 16 / 8 | 0.37 / 0.59 | |
| F3 1w / 4w | −0.14 / −0.17 | −0.01 / 0.12 | −0.34 / −0.61 | | 13 / 6 | −0.06 / 0.80 | |
| F4 1w / 4w | −0.06 / −0.05 | −0.31 / −0.27 | 0.27 / 0.25 | | 12 / 7 | 0.02 / 0.11 | |
| F1 4w, JPY vs the other 7 G8 currencies | 0.26 | 0.26 | 0.26 | 1.14 | 15 | 0.28 | 0.16 |

Re-framings (`02_reframe.py`, declared after 01, USDJPY):

| Spec | Full | IS | OOS | t | H.10 06-09 |
|---|---:|---:|---:|---:|---:|
| F1 surprise (1w − 13w mean) | 0.02 | −0.05 | 0.12 | 0.08 | 0.54 |
| F1 13-week accumulation | −0.22 | 0.15 | −0.69 | −1.00 | 0.03 |
| F2 surprise | 0.09 | 0.22 | −0.09 | 0.37 | 0.43 |
| F2 13-week accumulation | −0.13 | 0.02 | −0.33 | −0.55 | 0.31 |

## Why it fails

* The weekly totals mix hedged flows with unhedged ones. Bank and lifer bond purchases
  are largely FX-hedged, which nets the currency leg out. Only the unhedged part moves
  USDJPY, and the weekly release does not split it out. The monthly by-investor-type
  tables do, but at a month's lag and with about 240 observations.
* 2006-09 (carry-trade build-up and unwind) is the only window where the flows "work"
  (0.3-0.8 on H.10). After 2010, USDJPY is driven by the BoJ-Fed rate gap, which the
  flows follow rather than lead.
* The basket cell is positive with stable IS/OOS, but it is one of 13 trials with t 1.1.
  The expected best-of-13 under the null is about 0.4 at this sample length.

## Variants tried

9 (01) + 4 (02) = **13 configurations**. Nothing is deployable.

## Files

`code/fx-majors/mof-japan-flows/fetch_mof.py`, `01_screen.py`, `02_reframe.py`, and
CSV/parquet outputs. New cache: `data/MOF_JP_portfolio_flows_w.parquet`. No alpha spec.
