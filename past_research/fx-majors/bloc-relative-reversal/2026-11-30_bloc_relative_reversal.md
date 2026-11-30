# Relative reversal inside currency blocs — Failed

**Asset class:** `fx-majors` · **Short name:** `bloc-relative-reversal` · **Date:** 2026-11-30
**Status:** **Failed.** The pre-declared primary book scores 0.48 full / 0.57 IS / 0.30
OOS on `=X` 2010-26. On the fresh samples it scores **−0.44** on H.10 1986-98 and 0.01 on
H.10 2000-09. The European bloc, which no earlier test had seen, is about zero
everywhere and −0.6 to −0.9 on 1986-98. A re-framing that selects crosses with a
data-chosen mean-reversion regime reaches at most 0.29.

## Idea

Currencies of economies with similar fundamentals, such as the commodity exporters or
the European neighbours, are close substitutes for reserve managers and macro funds. An
idiosyncratic flow shock pushes one member away from its bloc, and part of the
displacement should revert over months. The bet is on relative reversal **inside** each
bloc only, so the dollar, risk-on/off and commodity factors are hedged by construction.

**What was and was not out of sample.** `terms-of-trade-fx` (2026-09-26) found a 6-month
AUD/CAD/NZD relative reversal post hoc: 0.66 on `=X`, 0.32 on H.10 2000-26. The
commodity bloc on 2000-26 is therefore *not* a fresh test. Fresh tests are the European
bloc (EUR/GBP/CHF) on every sample, and both blocs on H.10 1986-1998.

## Setup (`01_screen.py`, fixed before running)

* Blocs: COM = AUD CAD NZD and EUR = EUR GBP CHF. On H.10 before 1999 the EUR bloc is
  GBP/CHF only. JPY has no G10 substitute and is left out.
* Signal: −(log spot change over k months), demeaned inside the bloc, sum|w| = 1 per
  bloc. The bloc books are scaled to equal ex-ante vol, and the sum is scaled to 5 %
  (EWMA of the unit book's own returns, re-set at each rebalance).
* Grid: bloc {BOTH, COM, EUR} × k {3, 6, 12, combo} × rebalance {first row of month,
  first row of ISO week}, which is 24 configurations. **Primary: BOTH, k = 6, monthly.**
* `=X` 2010-26 is costed at the measured 00:00 UTC half-spread (IS 2010-19 / OOS 2020-26).
  Fed H.10 noon rates are run for 1986-98 and 2000-09 at 1 bp per side.

## Results (Sharpe, net)

| Spec | `=X` full | IS | OOS | t | Turn/yr | Cost bp/yr | H.10 86-98 | H.10 00-09 | ρ COT |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **BOTH k6 M (primary)** | **0.48** | 0.57 | 0.30 | 1.53 | 18 | 12 | **−0.44** | 0.01 | 0.15 |
| BOTH k6 W | 0.21 | 0.15 | 0.34 | 1.08 | 34 | 22 | −0.49 | −0.01 | 0.19 |
| BOTH k3 M / W | 0.30 / 0.42 | 0.42 / 0.21 | 0.05 / 0.84 | | 23 / 46 | 15 / 29 | −0.17 / −0.26 | −0.37 / −0.39 | |
| BOTH k12 M / W | 0.35 / 0.28 | 0.48 / 0.38 | −0.02 / 0.10 | | 15 / 29 | | −0.50 / −0.47 | −0.07 / 0.06 | |
| BOTH combo M / W | 0.33 / 0.22 | 0.41 / 0.14 | 0.14 / 0.37 | | 18 / 37 | | −0.47 / −0.41 | −0.01 / −0.15 | |
| COM k6 M | 0.50 | 0.57 | 0.40 | 2.41 | 11 | 9 | 0.10 | −0.02 | 0.22 |
| COM k6 W | 0.47 | 0.59 | 0.29 | 2.20 | 22 | 17 | −0.05 | −0.12 | 0.22 |
| COM k3 M / W | 0.29 / 0.30 | 0.17 / −0.14 | 0.46 / 0.95 | | | | 0.06 / −0.03 | −0.13 / −0.19 | |
| COM k12 M / W | 0.18 / 0.33 | 0.32 / 0.48 | −0.01 / 0.11 | | | | 0.16 / 0.03 | 0.02 / 0.22 | |
| COM combo M / W | 0.38 / 0.44 | 0.41 / 0.43 | 0.33 / 0.45 | 1.94 / 2.00 | | | 0.09 / 0.03 | 0.01 / −0.09 | |
| EUR k6 M / W | 0.01 / 0.01 | −0.02 / −0.16 | 0.07 / 0.27 | | | | −0.70 / −0.64 | −0.00 / 0.11 | |
| EUR k3 M / W | −0.05 / 0.27 | 0.15 / 0.26 | −0.40 / 0.29 | | | | −0.28 / −0.31 | −0.43 / −0.40 | |
| EUR k12 M / W | 0.22 / 0.16 | 0.34 / 0.17 | 0.02 / 0.14 | | | | −0.87 / −0.72 | −0.16 / −0.16 | |
| EUR combo M / W | 0.07 / 0.05 | 0.20 / −0.01 | −0.14 / 0.15 | | | | −0.74 / −0.61 | −0.07 / −0.15 | |

Reading:
* Only the commodity bloc works, and only on the 2010-26 `=X` sample that the earlier
  study had already mined. On H.10 2000-09 it is about 0, and on 1986-98 it is 0.0-0.16.
* The European bloc is a clean rejection. In the ERM/EMS years (1986-98) GBP/CHF relative
  moves *trended*, with Sharpe −0.6 to −0.9 for the reversal bet.
* The k = 3 weekly OOS cells (0.84 and 0.95) are the best of 24 in a period with no
  matching IS support (0.21 and −0.14). That is the profile of noise.

## Re-framing (`02_regime_pairs.py`, 4 configurations, declared after 01)

Let the data choose the substitutes, point in time. At each month start, fit an AR(1) on
the trailing 756 rows of every one of the 21 crosses and keep those whose half-life is
below H. Trade each kept cross on −clip(z/2, ±1) of its log level against an L-row mean,
re-set weekly, with crosses at equal risk and the book at 5 %.

| H (rows) | L | `=X` full | IS | OOS | Turn/yr | Cost bp/yr | crosses kept | H.10 87-98 | H.10 01-09 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 60 | 20 | 0.19 | 0.26 | 0.01 | 76 | 41 | 7.9 | −0.28 | 0.35 |
| 60 | 60 | 0.07 | 0.05 | 0.27 | 66 | 36 | 7.9 | −0.16 | −0.33 |
| 120 | 20 | 0.29 | 0.38 | 0.06 | 85 | 46 | 14.2 | 0.05 | 0.27 |
| 120 | 60 | 0.18 | 0.20 | 0.27 | 71 | 39 | 14.2 | −0.20 | −0.33 |

The AR(1) half-life on 3-year windows is biased short, so 8-14 of 21 crosses always
"qualify". The selection carries no information, and costs eat about 40 bp/yr. The
drawdowns of this book (up to −58 %) come from the per-cross vol scaling levering up
crosses that had been flat. That would need a fix if the book were ever a candidate,
which it is not.

## Why it fails

Relative moves between close substitutes do not revert reliably at 1-12 month horizons.
The one bloc where they did in 2010-26, AUD/CAD/NZD, is the well-known AUDNZD/AUDCAD
range regime of the last 15 years, and it does not hold in 1986-2009. Persistent
relative policy cycles (the 1990s ERM crisis, the RBNZ/RBA divergence) produce trends,
not reversion, in exactly the pairs one would call substitutes.

## Variants tried

24 (01) + 4 (02) = **28 configurations**. The best full-sample result is 0.50 (COM k6 M),
which is 0.10 / −0.02 on H.10. Nothing is deployable.

## Files

`code/fx-majors/bloc-relative-reversal/01_screen.py`, `02_regime_pairs.py`, CSV/parquet
outputs next to them. No alpha spec.
