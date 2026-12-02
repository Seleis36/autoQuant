# return-seasonality — same-calendar-month returns, earnings months only

**Status: Failed standalone; kept as a blend sleeve.** The classic Heston-Sadka seasonality
has decayed in S&P 500 names. The 6–20-year same-month signal makes 0.32 net full and 0.93
IS, but −0.04 OOS. One split, specified before it was run, holds in both halves. In the
months where a firm is expected to report earnings, the long-lag seasonal return
*persists* and the short-lag (1–5 year) same-month return *reverses*.

The IS-signed composite on those names makes **0.81 full / 1.34 IS / 0.46 OOS** net at
5 bp (vectorbt: 0.85 / 1.36 / 0.51). Its correlation with the deployed blend is 0.01, and
adding it lifts that blend from 0.80 to 0.91 OOS (`large-cap-blend-v2`). Against that, it
turns over 24× a year (0.28 OOS at 10 bp), and the deflated Sharpe over the 64 variants
tried is 0.63. It is a diversifier, not a strategy.

Date: 2026-12-02 · Asset class: us-large-cap · IS 2011-01 → 2017-12 / OOS 2018-01 →
2026-10, the split fixed in advance · pre-sample 2000-2010 (monthly, survivorship-biased) ·
5 bp per side.

Code: `code/us-large-cap/return-seasonality/`
* `rs_common.py` holds the signals; `screen1.py`–`screen4_robust.py` are the screens.
* `strategy.py` (`seasonal_weights`), `lookahead_check.py` (truncation test),
  `vbt_check.py` and `blend_check.py` are the deliverable and its checks.

New data: `code/us-large-cap/shared/fetch_pre2010.py` writes
`data/SP500_close_pre2010.parquet`. It holds adjusted daily closes for 1990-01 → 2010-01,
509 of the 646 names, and is chained to the cache on returns only.

## 1. Idea

Heston & Sadka (2008) find that a stock's return in calendar month *m* is predicted by its
returns in month *m* of past years, at every annual lag up to 20 years. Keloharju,
Linnainmaa & Nyberg (2016) find the same for "same-month minus other-month" returns, across
assets. Candidate mechanisms include recurring flows, earnings-announcement timing, and
seasonal risk.

The signal needs long histories, so it was untried in this repo, whose panel starts in
2010. It is a monthly sort with no link to momentum, fundamentals or text, so it would be a
natural uncorrelated sleeve.

## 2. Construction

* **Monthly returns.** Daily simple returns are compounded per calendar month, with ≥ 10
  valid days required. Pre-2010 days with |r| > 50 % are dropped, since the panel's own
  bad-print mask covers only 2010+.
* **Signals for month t+1**, at the close of the last NYSE session of month t:
  * `same(a..b)` is the mean return in calendar month t+1 over the years a..b back (row
    lags 12y − 1).
  * `smo(a..b)` is `same` minus the mean of all *other* months in the same 12·b-month
    window.
  * At least 5 years must be present.
* **Book.** Sector-demeaned winsorised z-scores over PIT members, then a quintile or linear
  dollar-neutral book at gross 1, held one month. Costs are 5 bp per side on Σ|Δw|.

## 3. Results

### 3.1 Screen 1 — all members (`screen1.py`, 40 books)

| signal | IC (t) | IC IS / OOS | gross full | net full / IS / OOS (sector, quintile) |
|---|---|---|---|---|
| same 1–5 y | −0.015 (−2.1) | −0.024 / −0.008 | −0.38 | −0.64 / −1.22 / −0.37 |
| same 1–20 y | 0.008 (1.3) | 0.017 / 0.001 | 0.34 | 0.04 / 0.34 / −0.13 |
| same 6–20 y | 0.017 (2.8) | 0.030 / 0.006 | 0.63 | 0.29 / 0.88 / −0.04 |
| smo 1–5 y | −0.020 (−2.9) | −0.027 / −0.015 | −0.55 | −0.81 / −1.24 / −0.64 |
| smo 2–20 y | 0.009 (1.6) | 0.020 / 0.001 | 0.59 | 0.24 / 0.82 / −0.08 |
| smo 6–20 y | 0.018 (3.1) | 0.032 / 0.006 | 0.73 | 0.38 / 1.12 / −0.05 |

Linear books and non-neutral books tell the same story. Long-lag seasonality worked in
2011-17 (net 0.9–1.15) and has been dead since 2018. Short-lag same-month returns *reverse*.

### 3.2 Pre-sample and decay (`screen2.py` (a), monthly returns, gross quintile Sharpe)

| signal | IC t 2000-10 | IC t 2011-17 | IC t 2018-26 | gross Sh 2000-10 / 2011-17 / 2018-26 |
|---|---|---|---|---|
| smo 1–5 y | **+3.9** | **−2.8** | −1.5 | 1.32 / −1.08 / −0.43 |
| smo 2–20 y | +5.3 | +2.3 | +0.2 | 1.38 / 1.10 / 0.26 |
| smo 6–20 y | +3.9 | +3.9 | +0.8 | 1.01 / 1.28 / 0.24 |

The paper's effect was strong in 2000-10 at every lag. After publication (2008) the short
lags flipped sign, and since 2018 the long lags have faded too. This is textbook
post-publication decay. The 2000-10 panel lacks delisted names, which matters less here than
for a long-only signal.

### 3.3 Earnings months (`screen2.py` (c), specified before it was run)

"Expected earnings month" means the firm announced in calendar month t+1 one year earlier,
which is known in advance (`SP500_earnings_dates.parquet`). Sector-neutral quintile books,
net:

| signal (IS-chosen sign) | earnings-month names | other names |
|---|---|---|
| +smo 6–20 y | **0.52 / 0.63 / 0.45** | −0.20 / 0.26 / −0.47 |
| −smo 1–5 y | **0.68 / 1.23 / 0.36** | 0.11 / 0.07 / 0.13 |

Both effects live in the reporting month, so this is an earnings-announcement seasonality.
Two things are going on. Firms whose announcement months have been good over the long run
keep earning a premium in them, which fits Chang, Hartzmark, Solomon & Soltes (2017) on
seasonal earnings news. Recent announcement-month returns mean-revert, which fits this
repo's finding that good prints reverse (`earnings-event-drift`).

### 3.4 The composite (`screen3.py`, `screen4_robust.py`)

score = z(smo 6–20) − z(smo 1–5), on expected-earnings-month names only.

| variant | net full / IS / OOS | vol | max DD | turnover | names |
|---|---|---|---|---|---|
| quintile | 0.80 / 1.34 / 0.44 | 7.3 % | −19.9 % | 24 | 55 |
| **linear (spec)** | **0.81 / 1.34 / 0.46** | 6.3 % | −12.4 % | 24 | 136 |
| quintile, beta-hedged | 0.78 / 1.29 / 0.45 | 7.0 % | −19.5 % | 25 | |
| spec at 2 bp / 10 bp | 0.93 / 1.47 / 0.57 · 0.62 / 1.12 / 0.28 | | | | |

The linear spec makes CAGR 5.0 % at gross 1, with a gross Sharpe of 1.01.

**Neighbourhood** (linear, 5 bp):

| change from the spec | net full / OOS |
|---|---|
| short-lag window 1–3 / 1–7 / 2–5 y | 0.75 / 0.37 · 0.58 / 0.42 · 0.83 / 0.60 |
| long-lag window 4–20 / 8–20 / 6–15 / 6–25 y | 0.76 / 0.30 · 0.73 / 0.44 · 0.80 / 0.37 · 0.77 / 0.32 |
| short-lag weight 0.5 / 2.0 | 0.66 / 0.38 · 0.83 / 0.45 |

Every neighbour is positive in both halves (OOS 0.30–0.60). The spec sits in the middle of
that range and was not picked as its peak.

**Yearly net Sharpe:** 2011 0.1, 2012 2.8, 2013 1.6, 2014 0.0, 2015 1.7, 2016 1.9, 2017 1.0 |
2018 1.7, 2019 1.3, 2020 0.5, **2021 −1.0, 2022 −0.9**, 2023 2.4, 2024 0.0, 2025 0.8,
2026 −0.1.

**Breadth:** months in the Jan/Apr/Jul/Oct reporting cycle hold 200+ names, the others
25–90. Thick months make 0.87 full / 0.68 OOS and thin months 0.87 / 0.33. Breadth is not a
hidden concentration bet.

![seasonality](figures/01_seasonality.png)

## 4. Honesty checks

* **Truncation test** (`lookahead_check.py`). Inputs (prices, membership, earnings rows)
  were cut at 7 dates: 4 month-ends and 3 mid-month. Weights at the cut equal the
  full-sample weights exactly (max |Δw| = 0). The signal uses returns only, so adjustment
  re-basing cannot matter.
* **vectorbt** (`vbt_check.py`): `from_orders` targetpercent at 5 bp gives 0.85 / 1.36 /
  0.51, with daily ρ 0.985 to the research engine. The gap is drifting versus constant
  weights within the month.
* **Multiple testing.** 64 books were run: 40 + 9 + 3 + 12, plus 18 descriptive pre-sample
  cells. The deflated Sharpe of the spec's 0.81 full Sharpe over 64 trials is **0.63**, so
  as a stand-alone strategy it is not significant. The sign of the short-lag leg was set on
  2011-17 data. In 2000-10 the sign was the opposite, which makes it the most fragile choice
  here. OOS IC (−0.015, t −1.5) kept the IS sign.
* **Survivorship.** The panel and the pre-2010 store lack delisted names. A dollar-neutral
  monthly sort is far less exposed than a long-only book.

## 5. Correlation and blend value (`blend_check.py`, return level)

Daily ρ with the deployed sleeves: RM −0.06, QVC +0.01, TXT −0.04, REC +0.01, blend +0.01.

| blend, equal risk on 2011-17 vol, 10 % IS vol | full | IS | OOS |
|---|---|---|---|
| deployed 4 sleeves (RM, QVC, TXT, REC) | 1.01 | 1.54 | 0.80 |
| + seasonal sleeve | **1.24** | 1.98 | **0.91** |

The weight-level version with netted costs is the `large-cap-blend-v2` idea in this session.

## 6. Verdict

* Standalone: **Failed.** Net 0.81 full / 0.46 OOS, a deflated Sharpe of 0.63, and
  cost-fragile (0.28 OOS at 10 bp).
* As a sleeve it is uncorrelated with everything deployed, positive in both halves across
  its whole neighbourhood, and raises blend OOS by about 0.1.
* Spec and deployable weights: `alphas/us-large-cap/return-seasonality/spec.md`,
  `code/us-large-cap/return-seasonality/strategy.py` (`seasonal_weights`).
