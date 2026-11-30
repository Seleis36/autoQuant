# Fading (or following) extreme vol-normalised moves per pair — Failed

**Asset class:** `fx-majors` · **Short name:** `extreme-move-fade` · **Date:** 2026-11-30
**Status:** **Failed.** The pre-registered fade of extreme 1-5 day moves loses: the
primary cell scores −0.30 on `=X` 2010-26 with correctly sized positions, and −0.40 /
−0.46 on H.10 1990-98 / 2000-09. Following the same moves, the post-hoc rival, is
mildly positive on H.10 before 2010 (0.1-0.4) but scatters around zero on `=X` 2010-26
(−0.20 to 0.33 across the grid). No cell is robust across neighbours.

## Idea

Dealers absorb one-sided customer flow and lay off the inventory at a concession over the
following days. Krohn, Mueller & Whelan (2021) document dealer-inventory reversals around
the fixes, and Glebkin models dealer risk-bearing limits. At daily frequency this
predicts that unusually large, vol-normalised multi-day moves partially reverse within a
week. Earlier fx-majors screens tested unconditional basket reversal (dead) and 1-day
cross-sectional reversal (gross 0.48, cost-killed at 2 bp). The time-series fade of
*extreme* moves per pair was listed as "not reached". It trades rarely, so it is cheap.

## Setup (`01_screen.py`, fixed before running)

Per currency vs USD (7 pairs): z = k-row log change / (EWMA-60 daily vol at the previous
row × √k). When |z| > θ, take −sign(z) and hold 5 rows; a new trigger restarts the hold.
Grid: k {1, 3, 5} × θ {1.5, 2.0, 2.5}. **Primary: k = 3, θ = 2.0.** A declared
conditioning variant trades the primary only when VIX (previous US close) is below its
252-day median, on the view that calm-market shocks are liquidity and stress moves trend.
The samples are `=X` 2010-26 at the measured 00:00 UTC half-spread, and H.10 1990-98
(EUR excluded) and 2000-09 at 1 bp.

## Results

### 01 — fade, book scaled to 5 % vol (10 configurations)

| Spec | `=X` full | IS | OOS | Turn/yr | H.10 90-98 | H.10 00-09 |
|---|---:|---:|---:|---:|---:|---:|
| **k3 θ2.0 (primary)** | **−0.45** | −0.64 | −0.19 | 43 | −0.39 | −0.56 |
| k1 θ1.5 / 2.0 / 2.5 | 0.02 / 0.03 / −0.44 | 0.14 / 0.13 / −0.12 | −0.16 / −0.12 / −0.91 | 83 / 62 / 43 | −0.66 / −0.60 / −0.51 | −0.55 / −0.54 / −0.34 |
| k3 θ1.5 / 2.5 | −0.21 / −0.11 | −0.19 / −0.25 | −0.24 / 0.09 | 62 / 28 | −0.44 / −0.21 | −0.67 / −0.30 |
| k5 θ1.5 / 2.0 / 2.5 | 0.05 / 0.12 / 0.18 | 0.15 / 0.07 / 0.23 | −0.08 / 0.18 / 0.01 | 50 / 36 / 37 | −0.38 / −0.09 / 0.03 | −0.44 / −0.20 / −0.28 |
| k3 θ2.0, VIX below median | −0.36 | −0.67 | 0.06 | 36 | — | −0.40 |

The fade hypothesis is rejected. Every H.10 cell but one is negative, and so is the
primary on `=X`.

### 02 — the rival sign (post hoc, 11 configurations)

Following the moves, with costs charged again: k3 θ2.0 scores 0.37 / 0.54 / 0.12, H.10
0.19 / 0.40. The best cell, k3 θ2.0 held 10 rows, scores 0.46 / 0.59 / 0.25, H.10
0.41 / 0.50. Triggering on the 21 crosses instead gives −0.26. But this book used the
same book-level vol scalar as 01, and that scalar is wrong for a sparse signal. After a
flat spell the EWMA vol of the unit book is tiny, the scalar hits its cap, and the next
trigger is levered about 4× on top of 1/vol sizing. One cell drew down −115 %.

### 03 — sizing fixed, both signs (18 re-evaluations)

Every active pair position carries a fixed 2 % annual ex-ante vol (EWMA-60 of the pair,
known at the previous row). There is no book-level scalar, and book vol is 2-6 %.

| k | θ | Fade full / IS / OOS | Follow full / IS / OOS | Follow H.10 90-98 / 00-09 | Turn/yr |
|---:|---:|---|---|---|---:|
| 1 | 1.5 | −0.00 / 0.12 / −0.15 | −0.17 / −0.32 / 0.01 | 0.27 / 0.20 | 88 |
| 1 | 2.0 | 0.01 / 0.12 / −0.12 | −0.13 / −0.26 / 0.02 | 0.32 / 0.21 | 43 |
| 1 | 2.5 | −0.40 / −0.06 / −0.80 | 0.33 / −0.03 / 0.73 | 0.34 / 0.12 | 20 |
| 3 | 1.5 | −0.19 / −0.20 / −0.18 | 0.07 / 0.06 / 0.08 | 0.20 / 0.37 | 58 |
| **3** | **2.0** | **−0.30 / −0.51 / −0.09** | 0.22 / 0.41 / 0.03 | 0.21 / 0.32 | 25 |
| 3 | 2.5 | −0.02 / −0.26 / 0.21 | −0.03 / 0.21 / −0.24 | 0.01 / 0.11 | 9 |
| 5 | 1.5 | 0.04 / 0.06 / 0.00 | −0.13 / −0.17 / −0.09 | 0.14 / 0.20 | 44 |
| 5 | 2.0 | 0.13 / 0.00 / 0.28 | −0.20 / −0.07 / −0.34 | −0.05 / 0.02 | 20 |
| 5 | 2.5 | −0.00 / −0.35 / 0.30 | −0.03 / 0.32 / −0.32 | −0.19 / 0.10 | 6 |

(The fade columns on H.10 are the negatives of the follow columns, less twice the
cost: −0.65 to 0.10.)

## Why it fails

* Daily FX does not show the dealer-inventory reversal at multi-day horizons. That
  effect lives inside the day, around the fixes, where daily bars cannot reach it.
* Before 2010, extreme moves continued slightly (follow 0.1-0.4 on H.10). After 2010,
  neither direction is reliably different from zero, and signs flip between neighbouring
  cells (k1 θ2.5 vs k1 θ2.0, k3 θ2.0 vs k3 θ2.5). The "best" follow cell is a best-of-39.
* Lesson for the next researcher: never scale a sparse trigger book by the EWMA vol of
  its own past returns. Size each active position to a fixed ex-ante risk instead.

## Variants tried

10 (01) + 11 (02) + 18 (03) = **39 configurations**. Nothing is deployable.

## Files

`code/fx-majors/extreme-move-fade/01_screen.py`, `02_follow.py`, `03_fixed_risk.py`, and
CSV/parquet outputs. No alpha spec.
