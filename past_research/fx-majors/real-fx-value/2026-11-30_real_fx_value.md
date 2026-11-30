# Real-exchange-rate value on the G10 majors — Failed

**Asset class:** `fx-majors` · **Short name:** `real-fx-value` · **Date:** 2026-11-30
**Status:** **Failed.** Spot-only currency value has an in-sample Sharpe of about 0.5 in
2010-19, but it loses about 0.5 out of sample in 2020-26 in every one of 16
configurations. On the independent Fed H.10 sample, 1986-2009, it is about 0.1. Best
full-sample result: 0.17.

## Idea

Asness, Moskowitz & Pedersen (2013) and Menkhoff, Sarno, Schmeling & Schrimpf ("Currency
Value", RFS 2017): currencies that are cheap in real (CPI-deflated) terms appreciate as
purchasing-power deviations decay. The published Sharpe ratio is about 0.5 for simple
value and 0.8-0.9 for value adjusted for fundamentals. Those figures are for excess
returns that include carry. Value pays mostly through spot reversion, so it is the one
classic FX factor that a sim book with no carry accrual could still harvest. The previous
fx-majors cycles flagged it as untested ("long-horizon value ... not tested here").

## Data and timing

* **BIS real effective exchange rates** (`WS_EER`, CPI-based). The narrow 27-economy
  basket runs from 1964 and the broad 64-economy basket from 1994. The nominal EER is
  used as a control. The new fetcher `code/fx-majors/shared/fetch_bis_eer.py` caches
  `data/BIS_EER_{RN,RB,NN}_m.parquet`. FRED's OECD CPI series are stale (the US series
  ends 2025-04 and Japan 2021-06), so I did not build bilateral CPI-deflated rates.
* **Publication lag:** the month-M value is out by mid-M+1 (on 2026-11-30, October was
  already published). It is used only from the **first day of M+2**. The book rebalances
  on the first `=X` row of each month and holds for a month.
* Prices: `=X` 2010-2026 (IS 2010-19 / OOS 2020-26, the fixed fx-majors split), costed
  at the measured 00:00 UTC Dukascopy half-spread. The independent sample is Fed H.10
  noon rates 1986-2009 (all eight currencies floating), at 1 bp per side. EUR enters
  only from 1999, so the pre-1999 cross-section has 7 currencies. Every book is scaled
  to 5 % ex-ante vol (EWMA, re-set monthly).

## Pre-declared variants (`01_screen.py`, 12 configurations)

Signal → demeaned across the cross-section, sum|w| = 1. G8 = USD + 7 (the book can hold
a net dollar position). X7 = the 7 non-USD currencies demeaned (USD-neutral).

| Spec | Univ | `=X` full | IS | OOS | t | MaxDD | Turn/yr | H.10 86-99 | H.10 00-09 | ρ COT |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **P** V10: −(x − 120m mean) | G8 | 0.05 | 0.51 | −0.59 | 0.19 | −25 % | 3.0 | 0.06 | 0.09 | 0.00 |
| P | X7 | 0.17 | 0.58 | −0.41 | 0.76 | −22 % | 3.5 | 0.15 | −0.06 | −0.03 |
| A1 V5 (60m mean) | G8 | 0.03 | 0.34 | −0.42 | 0.13 | −19 % | 3.7 | 0.07 | −0.08 | 0.07 |
| A1 | X7 | 0.08 | 0.47 | −0.50 | 0.32 | −21 % | 4.3 | 0.11 | −0.10 | 0.02 |
| A2 AMP5: −(x_t − x_t−60) | G8 | 0.11 | 0.51 | −0.46 | 0.46 | −22 % | 3.2 | **0.68** | 0.17 | −0.02 |
| A2 | X7 | 0.11 | 0.53 | −0.50 | 0.48 | −22 % | 3.5 | 0.67 | 0.14 | −0.03 |
| A3 V10 on nominal EER | G8 | 0.06 | 0.49 | −0.61 | 0.26 | −26 % | 3.1 | −0.13 | 0.28 | −0.09 |
| A3 | X7 | 0.10 | 0.48 | −0.53 | 0.43 | −23 % | 3.4 | −0.15 | 0.26 | −0.11 |
| A4 V10 broad basket | G8 | 0.01 | 0.45 | −0.60 | 0.03 | −24 % | 3.0 | — | 0.02 | 0.00 |
| A4 | X7 | 0.11 | 0.48 | −0.42 | 0.47 | −21 % | 3.4 | — | −0.00 | −0.01 |
| A5 V10 rank weights | G8 | 0.07 | 0.50 | −0.54 | 0.31 | −20 % | 4.3 | 0.05 | 0.01 | 0.01 |
| A5 | X7 | 0.15 | 0.56 | −0.44 | 0.67 | −19 % | 4.7 | 0.09 | −0.06 | 0.02 |

Cost drag is 1.6-2.6 bp/yr, so turnover is irrelevant here.

## Re-framings (`02_reframe.py`, 4 configurations, declared after 01)

The OOS loss is the **yen**. It was the cheapest G10 currency in real terms through
2020-24 and kept getting cheaper. On the unit book of P/G8 it cost −204 bp/yr OOS, while
the six other currencies earned +88 bp/yr between them. Two filters, fixed before running:

| Filter | Univ | Full | IS | OOS | H.10 86-99 | H.10 00-09 |
|---|---|---:|---:|---:|---:|---:|
| R1 trend-confirmed (keep a value position only if the 3m REER change agrees) | G8 | −0.10 | 0.15 | −0.45 | −0.01 | 0.04 |
| R1 | X7 | −0.35 | −0.17 | −0.57 | 0.26 | −0.41 |
| R2 extremes only (\|z\| > 1) | G8 | −0.02 | 0.36 | −0.55 | 0.03 | 0.21 |
| R2 | X7 | 0.08 | 0.46 | −0.47 | 0.02 | 0.15 |

Diagnostic (not a candidate): P/G8 without JPY is 0.09 full / 0.32 IS / −0.25 OOS, and
without both JPY and CHF it is 0.08 / 0.36 / −0.33. So the yen is the largest loser, but
it is not the only reason value fails after 2020.

## Why it fails

* Spot-only value in G10 is weak in every sample tested. The only strong cell is the AMP
  5-year real change on 1986-99 (0.68), the era the published results come from. In
  2000-09 it is 0.1-0.2, in 2010-19 0.5, and in 2020-26 negative.
* G10 real exchange rates are dominated by persistent policy-rate regimes. Japan's
  zero-rate policy against the 2022-24 global hiking cycle pushed the yen far below any
  trailing mean, and the "cheap" currency carried a large negative rate differential.
  The fundamentals-adjusted value of Menkhoff et al. would need productivity, NFA and
  output-gap panels that are not freely scriptable at monthly frequency.
* The book makes about 12 decisions a year on a handful of slow positions, so even a true
  0.3 edge could not be told apart from zero in 17 years of `=X` data.

## Variants tried

12 (01) + 4 (02) = **16 configurations**, plus 2 diagnostic leave-out runs. The best
full-sample Sharpe is 0.17 (P/X7), the best OOS is −0.41, and none is deployable.

## Files

* Code: `code/fx-majors/real-fx-value/01_screen.py`, `02_reframe.py`, CSVs next to them.
* Shared: `code/fx-majors/shared/fetch_bis_eer.py` (BIS REER/NEER, narrow and broad).
* No alpha spec: nothing is deployable.
