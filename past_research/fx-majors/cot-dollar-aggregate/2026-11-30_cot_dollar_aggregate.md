# Aggregate IMM dollar positioning → the dollar level — Failed

**Asset class:** `fx-majors` · **Short name:** `cot-dollar-aggregate` · **Date:** 2026-11-30
**Status:** **Failed.** The positioning reversal that works across currencies (the
deployed `cot-positioning`, which is USD-neutral) does **not** work on the dollar level.
Fading speculators' aggregate USD position scores −0.22 full / −0.32 IS / −0.08 OOS
(primary), and −0.85 on H.10 2000-09. Following them instead (post hoc) gives 0.19 full
(t 0.9). That is mostly dollar trend-following: return correlation 0.57 with 13-week
dollar momentum, and the residual on trend is 0.03.

## Idea

Every Friday the market reads the "aggregate IMM dollar position": speculators' net
exposure across the CME currency futures in USD terms. The deployed COT book demeans its
signal across the 7 currencies, so it never uses this dimension. The hypothesis was that
positioning reversal also applies to the dollar level. When speculators are aggregate
short USD at an extreme, or have just built that position, the dollar should strengthen.

## Setup (`01_screen.py`, fixed before running)

* Aggregate foreign-long share in USD notional: Σ_c net_c × size_c × px_c / Σ_c OI_c ×
  size_c × px_c. Contract sizes: EUR 125k, JPY 12.5m, GBP 62.5k, AUD/CAD/NZD 100k,
  CHF 125k. Prices are the report-date close (H.10 before 2010-08, `=X` after).
  Computed for legacy non-commercials (NC), TFF leveraged funds (LEV) and TFF asset
  managers (AM). The ICE US dollar index future's NC net share is the DX measure.
* Legs per group: −z(level, 156 weeks) and −z(4-week change), averaged. The book holds
  s/7 on each of the 7 currencies vs USD, with s = clip(signal/2, ±1) at a fixed 5 %
  ex-ante risk on the equal-weight basket. Weekly, on the first `=X` row of the ISO week,
  using the latest report released before its 00:00 UTC stamp (the deployed release
  rule). Measured costs.
* **Primary: composite of the three FX groups.** The samples are `=X` 2010-26 and H.10
  2000-09 at 1 bp; LEV/AM start in 2006-06.

## Results

### 01 — contrarian (6 configurations)

| Spec | `=X` full | IS | OOS | t | Turn/yr | H.10 00-09 | H.10 07-09 | ρ COT |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **COMP_FX (primary)** | **−0.22** | −0.32 | −0.08 | −1.03 | 4.7 | −0.85 | −1.18 | 0.05 |
| NC | −0.28 | −0.35 | −0.17 | −1.31 | 5.6 | −0.78 | −0.90 | 0.04 |
| LEV | −0.16 | −0.38 | 0.17 | −0.74 | 5.9 | −0.33 | −0.60 | 0.09 |
| AM | −0.15 | −0.13 | −0.19 | −0.65 | 6.6 | −0.63 | −1.15 | 0.03 |
| DX (ICE dollar index) | 0.10 | −0.17 | 0.48 | 0.43 | 5.8 | −0.58 | −0.93 | 0.09 |
| COMP_ALL (+DX) | −0.15 | −0.30 | 0.07 | −0.70 | 4.3 | −0.76 | −1.16 | 0.07 |

COT + COMP_FX (two ~5 % books summed): 0.65 / 0.70 / 0.58 vs COT alone 0.80 / 0.91 / 0.64.

### 02 — the rival sign and its trend control (post hoc, 6 configurations)

| Spec | `=X` full | IS | OOS | t | H.10 00-09 |
|---|---:|---:|---:|---:|---:|
| Follow, composite | 0.19 | 0.29 | 0.06 | 0.90 | 0.81 |
| Follow, level legs | 0.25 | 0.39 | 0.01 | 1.08 | 0.68 |
| Follow, 4-week change legs | 0.03 | 0.02 | 0.04 | 0.15 | 0.64 |
| Dollar TSMOM 13 weeks | 0.01 | 0.12 | −0.15 | 0.04 | 0.39 |
| Dollar TSMOM 52 weeks | 0.02 | 0.09 | −0.08 | 0.09 | 0.55 |
| Follow composite, residual on TS13 + TS52 (rolling 156-week OLS) | 0.03 | −0.12 | 0.18 | 0.17 | — |

Return correlation of follow-composite with TS13 is 0.57, and with TS52 0.37.

## Why it fails

* Positioning *across* currencies reverses, because relative flows overshoot and revert.
  Positioning in the dollar *level* follows the dollar trend, because speculators chase
  dollar moves. It is therefore right when the dollar trends (2000-09) and flat when it
  does not (2010-26), exactly like dollar time-series momentum, which is dead in
  2010-26.
* Once trend is removed there is nothing left (0.03). The aggregate dollar dimension adds
  no information to the deployed USD-neutral book.

## Variants tried

6 (01) + 6 (02) = **12 configurations**. Nothing is deployable.

## Files

`code/fx-majors/cot-dollar-aggregate/01_screen.py`, `02_follow.py`, and CSV/parquet
outputs. It uses the shared COT caches; the cached reports run to 2026-09-29 because of
the cftc.gov 403 noted in `small-trader-cot`. No alpha spec.
