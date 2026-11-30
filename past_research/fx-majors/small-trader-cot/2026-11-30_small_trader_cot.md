# Small-trader (CFTC non-reportable) positioning, contrarian — Failed

**Asset class:** `fx-majors` · **Short name:** `small-trader-cot` · **Date:** 2026-11-30
**Status:** **Failed.** Fading small traders in the CME currency futures scores 0.36
full / 0.08 IS / 0.77 OOS on `=X` 2010-26 (measured costs, 5 % vol). It loses on H.10
1990-98 (−0.29). Its information beyond the deployed `cot-positioning` book is
**negative** (residual −0.19), and an equal-risk blend with that book makes it worse
(0.68 / 0.42 vs 0.80 alone). The OOS strength is 4-week price reversal, which had an
unusually good 2020-26 (0.84 OOS, −0.23 IS).

## Idea

The CFTC's *non-reportable* positions belong to traders below the reporting threshold.
They are the only free, long-history (1986+) proxy for retail FX speculation. Retail
positioning worked as a contrarian signal in spot-BTC (the retail long/short account
ratio, 1.25/1.53 OOS), and the previous fx-majors cycle suggested retail sentiment as the
next positioning source to test. Hypotheses, fixed before running:

* **H1 (contrarian):** fade small traders' net share of open interest. Legs are the level
  (−z, 156 weeks) and the 4-week change (−z), averaged into a composite. This is the
  template of the deployed COT book.
* **H1r (rival):** follow them.

**Mechanical caveat.** Total longs equal total shorts equal OI, so NR net = −(NC net +
C net). Small-trader positioning is a linear combination of the speculator and hedger
nets that the deployed book already uses (it fades legacy non-commercials plus the TFF
groups). The question is whether this combination carries anything the deployed book
does not.

## Data and book

* New parser `code/fx-majors/small-trader-cot/fetch_nr.py` reads the CFTC legacy
  futures-only history with the non-reportable and spreading columns into
  `data/CFTC_COT_legacy_fx_nr_w.parquet` (1986 → report of 2026-11-17). The OI identity
  `NC long + NC spread + C long + NR long = OI` holds exactly. Release timing is the
  deployed holiday- and shutdown-aware `fetch_cot_fx._avail`.
* **cftc.gov now returns HTTP 403 to the `curl/8.5.0` User-Agent** that
  `code/fx-majors/shared/fetch_cot_fx.py` sends; a browser-style agent string is served.
  The shared COT caches here stop at the 2026-09-29 report. The deployed COT book's
  `refresh_current_year()` uses that agent, so its weekly refresh is probably failing on
  the trading host. This is flagged in the PR; the shared module was not changed because
  a live runner imports it.
* Book: first `=X` row of each ISO week, using the latest report released before its
  00:00 UTC stamp. Demeaned across the 7 currencies (USD-neutral), sum|w| = 1, 5 % vol
  (EWMA 126d, re-set weekly, cap 3). Costs are the measured 00:00 UTC half-spreads. H.10
  noon rates 1990-98 (EUR excluded) and 2000-09 at 1 bp.

## Results

### 01 — screen (`01_screen.py`, 6 configurations)

| Leg | Sign | `=X` full | IS | OOS | t | Turn/yr | Cost bp/yr | H.10 90-98 | H.10 00-09 | ρ COT |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| level | fade | 0.16 | 0.02 | 0.36 | 0.67 | 29 | 16 | −0.25 | 0.13 | 0.51 |
| level | follow | −0.22 | −0.08 | −0.43 | −0.95 | 29 | 16 | 0.17 | −0.24 | −0.51 |
| change 4w | fade | 0.41 | 0.28 | 0.59 | 1.76 | 63 | 34 | −0.31 | 0.57 | 0.26 |
| change 4w | follow | −0.55 | −0.41 | −0.74 | −2.35 | 63 | 34 | 0.17 | −0.77 | −0.26 |
| **composite** | **fade** | **0.36** | 0.08 | 0.77 | 1.56 | 51 | 28 | −0.29 | 0.45 | 0.48 |
| composite | follow | −0.48 | −0.19 | −0.89 | −2.04 | 51 | 28 | 0.17 | −0.62 | −0.48 |

Equal-risk blend, composite fade + deployed COT: **0.68 full / 0.58 IS / 0.82 OOS** vs
COT alone 0.80 / 0.91 / 0.64.

### 02 — controls and re-framings (`02_controls.py`, 5 configurations)

| Book | Full | IS | OOS |
|---|---:|---:|---:|
| NR composite fade (01) | 0.36 | 0.08 | 0.77 |
| C1 4-week price reversal (−z of 20-row spot change), same book | 0.19 | −0.23 | **0.84** |
| C1 NR composite residualised on price reversal | 0.28 | 0.05 | 0.62 |
| R1 NR composite residualised on the deployed COT signal | **−0.19** | −0.32 | −0.00 |
| R1 blended with COT (ρ 0.06) | 0.42 | 0.42 | 0.43 |
| R2 extremes only (\|z\| > 1.5) | 0.10 | 0.11 | 0.08 |
| COT alone (reference) | 0.80 | 0.91 | 0.64 |

The correlation of the small traders' 4-week change with the 4-week spot change is
+0.34. They chase moves, so fading them is partly a reversal bet.

## Why it fails

* Small-trader positioning is a combination of the speculator and hedger positions that
  the deployed COT book already fades. Once that is removed, nothing is left (R1 −0.19).
* Standalone, the in-sample decade is flat (0.08). The good 2020-26 is the 4-week price
  reversal regime of those years, which was negative in 2010-19.
* H.10 1990-98 is negative for every fade leg. Pre-e-micro small traders were not the
  same population.

## Variants tried

6 (01) + 5 (02) = **11 configurations**. None is deployable alone or as an addition to
`cot-positioning`.

## Files

`code/fx-majors/small-trader-cot/fetch_nr.py`, `01_screen.py`, `02_controls.py`, and
CSV/parquet outputs. New cache: `data/CFTC_COT_legacy_fx_nr_w.parquet`. No alpha spec.
