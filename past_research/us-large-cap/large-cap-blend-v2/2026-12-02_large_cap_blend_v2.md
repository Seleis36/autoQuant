# large-cap-blend-v2 — the deployed four-sleeve blend plus the earnings-month seasonal sleeve

**Status: Working (recommended replacement for `large-cap-sleeve-blend`).** This adds
**SEAS** (`return-seasonality`), the earnings-month same-calendar-month composite, to the
four deployed sleeves. The rule is unchanged: equal risk on 2011-17 vol, levered to 10 % IS
vol, nothing fitted on 2018+.

The weight-level blend nets **1.25 full / 2.03 IS / 0.90 OOS** at 5 bp per side. On the same
data and code, the deployed v1 makes 1.00 / 1.56 / 0.77. CAGR goes from 14.0 % to 17.4 % and
max drawdown from −23.1 % to −20.6 %. Turnover rises from 42× to 51× and average gross is
unchanged (4.4). SEAS has daily ρ between −0.06 and +0.01 with every deployed sleeve.

Date: 2026-12-02 · Asset class: us-large-cap · IS 2011-01 → 2017-12 / OOS 2018-01 →
2026-10-09, the same fixed split as v1 · 5 bp per side, weight-level netting.

Code: `code/us-large-cap/large-cap-blend-v2/`
* **`strategy.py`** (`blend_weights`, `panel_inputs`) imports v1's `strategy.py` unchanged
  and adds SEAS.
* `calibrate.py` fixes the multipliers and runs leave-one-out and cost sensitivity.
* `lookahead_check.py` runs the truncation test; `vbt_check.py` and `figures.py` produce the
  cross-check and figures.

Spec: `alphas/us-large-cap/large-cap-blend-v2/spec.md`.

## 1. Why a v2

The us-large-cap memory says it plainly: no single S&P 500 signal clears ~0.65 OOS, and only
combining unrelated sleeves beats that. This session tested six new mechanisms:

| idea | result | report |
|---|---|---|
| analyst revisions | priced on the stamp day | `analyst-revision-drift` |
| return seasonality | earnings-month composite 0.81 / 1.34 / 0.46, ρ ≈ 0 to v1 | `return-seasonality` |
| overnight tug of war | dead | `overnight-tug-of-war` |
| earnings date delay | dead | `earnings-date-delay` |
| peer momentum | dead | `peer-connected-momentum` |
| EPS surprise | IS ≈ 0 | `eps-surprise-drift` |

One produced a sleeve that is positive in both halves and uncorrelated with everything
deployed. Its standalone Sharpe is too low, and its costs too high, to trade alone. Its
correlation with the blend is 0.01, so it should raise blend Sharpe by roughly
√(1 + (0.46/0.80)²) on the OOS figures.

## 2. Construction (`calibrate.py`)

* **Sleeves.** Each comes from its own `strategy.py` with default parameters, on the same
  panel through 2026-10-09.

  | sleeve | net full / IS / OOS | vol | avg gross | turnover |
  |---|---|---|---|---|
  | RM residual momentum | 0.63 / 0.61 / 0.65 | 10.6 % | 2.36 | 12.7 |
  | QVC fundamental quality | 0.63 / 1.16 / 0.40 | 2.6 % | 0.84 | 2.3 |
  | TXT filing-text similarity | 0.53 / 0.86 / 0.36 | 2.3 % | 1.02 | 5.6 |
  | REC post-inclusion reversal | 0.46 / 0.66 / 0.41 | 6.2 % | 0.16 | 16.4 |
  | **SEAS earnings-month seasonality** | **0.81 / 1.34 / 0.46** | 6.3 % | 1.00 | 24.1 |

* **Multipliers.** m_k = (1/IS vol_k) / Σ(1/IS vol) × L, where L puts the IS return-level
  blend at 10 % vol.
  * IS equal-risk weights: RM 0.060, QVC 0.325, TXT 0.349, REC 0.159, SEAS 0.108.
  * L = 6.98.
  * **MULT = RM 0.418, QVC 2.266, TXT 2.436, REC 1.107, SEAS 0.752.** The four v1
    multipliers shrink by about 9 % because SEAS takes part of the risk budget.
* **Blend.** W = Σ MULT_k · W_k, summed *before* costs so that opposite trades net.

## 3. Results (weight level, net)

| blend | full | IS | OOS | CAGR | max DD | vol | turnover | avg / max gross |
|---|---|---|---|---|---|---|---|---|
| **v2, 5 bp** | **1.25** | 2.03 | **0.90** | 17.4 % (OOS 13.9 %) | −20.6 % | 13.6 % | 50.6 | 4.36 / 6.39 |
| v2, 2 bp | 1.36 | 2.19 | 0.99 | 19.2 % | −18.9 % | | | |
| v2, 10 bp | 1.06 | 1.77 | 0.74 | 14.5 % | −23.3 % | | | |
| v1 (deployed four, same data), 5 bp | 1.00 | 1.56 | 0.77 | 14.0 % (OOS 12.1 %) | −23.1 % | 14.1 % | 42.0 | 4.44 / 6.30 |
| v2 without RM | 1.11 | 2.04 | 0.74 | | | | | 4.84 / 6.83 |
| v2 without QVC | 1.19 | 1.77 | 0.90 | | | | | 4.14 / 6.65 |
| v2 without TXT | 1.25 | 1.93 | 0.92 | | | | | 3.25 / 5.89 |
| v2 without REC | 1.17 | 1.86 | 0.81 | | | | | 4.53 / 5.25 |

* **Correlation and exposure.** v2 and v1 daily ρ is 0.94. ρ to SPY is 0.05 and average net
  exposure is +0.27 of capital. The beta hedges hold low-beta longs against the EW basket,
  as in v1. Since 2022, part of the return on that net long is the cash rate, which the
  research engine does not separate out; v1 has the same feature.
* **Yearly Sharpe:**

  | | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
  |---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
  | v2 | 4.0 | 1.2 | 1.4 | 2.5 | 1.2 | 0.9 | 3.3 | 2.0 | 0.4 | 1.3 | 2.3 | −0.7 | 0.8 | 1.3 | 0.1 | 0.5 |
  | v1 | 4.0 | 0.1 | 0.6 | 3.0 | 0.7 | 0.1 | 2.9 | 1.4 | −0.1 | 1.0 | 2.6 | −0.7 | 0.1 | 1.6 | −0.0 | 0.8 |

  SEAS raises the weak v1 years (2012, 2013, 2016, 2019, 2023) and does not help 2022.
* **Leave-one-out.** TXT now adds nothing to OOS: without it, OOS is 0.92 versus 0.90, with
  the same full-sample Sharpe. Choosing that from OOS would be selection, so the
  pre-registered all-sleeves rule stands. Dropping TXT is the obvious simplification if
  operational load (the EDGAR text pipeline) matters.

![blend v2](figures/01_blend_v2.png)

## 4. Honesty checks

* **Truncation lookahead** (`lookahead_check.py`). Every input is cut at d and compared with
  the full-sample weights on d. The cuts are prices re-based to d (dividend factor undone,
  later splits applied), XBRL facts and actions by filing date, filing text by filing date,
  index changes by effective date ≤ d+10, and earnings dates by date. The cut dates are
  2016-04-29 and 2026-08-31 (month-ends) and 2021-11-10 (mid-month). Results:

  | cut | RM | QVC | TXT | REC | SEAS | blend |
  |---|---|---|---|---|---|---|
  | 2016-04-29 | 2e-16 | **1.7e-3** | 4e-20 | 0 | 1e-16 | 3.9e-3 |
  | 2021-11-10 | 3e-16 | 2e-18 | 9e-19 | 0 | 9e-17 | 1e-16 |
  | 2026-08-31 | 4e-17 | 9e-19 | 5e-19 | 0 | 3e-16 | 2e-16 |

  **The 2016-04-29 QVC difference is a pre-existing backtest/live mismatch, not a
  lookahead** (`qvc_diag.py`, `qvc_latest_avg_patch.py`).
  * Only two names differ, BNY and DE, and only through market cap.
  * `xbrl.Fundamentals.latest_avg` keeps the shortest-duration share average per (ticker,
    period end), whatever its filing date. When a 3-month average for a period is first
    disclosed later (BNY's Q4-2015 in the May-2016 10-Q; DE's Jan-2016 quarter re-filed in
    2017), the full-sample run treats that period as unavailable until the later filing. A
    live run uses the earlier-filed 12-month average instead.
  * So the backtest uses *staler* share counts than live. No value is ever used before its
    filing date.
  * A versioned reader keeps every row that shortens the duration among rows filed so far.
    It gives a truncation diff of 8.7e-19 at the same cut. QVC net goes from 0.632 / 1.157 /
    0.404 to **0.625 / 1.132 / 0.405**, with daily ρ 0.9999. The quirk is immaterial.
  * The shared reader feeds the deployed v1, so it is left unchanged. The fix is in
    `qvc_latest_avg_patch.py` for the next revision of QVC. The v1 check (PR #21) never cut
    at a date that hits these two filings.
* **vectorbt** (`vbt_check.py`, `from_orders` targetpercent, 5 bp fees, at weights/3 because
  vectorbt cash accounts cannot borrow): **1.20 / 1.97 / 0.85**, daily ρ 0.999 with the
  research engine at the same scale (1.25 / 2.03 / 0.90). The small gap is drifting versus
  constant weights within the month.
* **How clean is the OOS?**
  * The v1 sleeves' and the blend rule's OOS are as reported in PR #21.
  * SEAS's own OOS is not pristine. Its earnings-month conditioning was specified *after*
    screen 1 had shown the unconditional signal dead in 2018+, though *before* the
    conditioning was run.
  * 64 seasonality books were evaluated on the full sample, and the deflated Sharpe of
    SEAS's 0.81 over 64 trials is 0.63.
  * The signs of both legs were set on 2011-17. All 10 neighbours of the spec are positive
    in both halves (OOS 0.30–0.60).
  * The blend's OOS gain (+0.13) therefore partly rests on a sleeve whose OOS (0.46) is an
    optimistic estimate. A haircut to ~0.3 for SEAS gives an expected v2 OOS of ~0.85.
* **Costs.** SEAS turns over its whole book every month, because the earnings-month cohort
  rotates. At 10 bp v2 still beats v1 (1.06 / 0.74 OOS vs 0.88 / 0.69).

## 5. Deployment notes

* **Replace v1; do not run alongside it.** The four shared sleeves would double. v1's
  `strategy.py` is imported, not copied, so a later change to v1 flows into v2.
* **New inputs:**
  * `data/SP500_close_pre2010.parquet` (static, from `fetch_pre2010.py`).
  * `data/SP500_earnings_dates.parquet`, refreshed at least quarterly with
    `fetch_earnings.py`. SEAS only reads announcement *months* from 11 months back, so a
    stale file affects only names whose reporting month shifted.
* **Gross cap.** The spec's maximum gross is 6.39 (v1: 6.29). Cap at 6.4.
* **Thin months.** SEAS holds 25–90 names in thin reporting months and 200+ in
  Jan/Apr/Jul/Oct. Its 0.752 multiplier keeps any single-name SEAS weight ≤ ~3 % of capital.
