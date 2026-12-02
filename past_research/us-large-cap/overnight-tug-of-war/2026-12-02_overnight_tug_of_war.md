# overnight-tug-of-war — overnight vs intraday return decomposition as a monthly signal

**Status: Failed.** Nothing works in S&P 500 names from 2011 to 2026:
* Akbas-Boehmer-Jiang-Koch's "daily tug of war" (the frequency of positive-overnight /
  negative-intraday days);
* its abnormal version;
* Lou-Polk-Skouras' overnight and intraday momentum;
* the overnight-minus-intraday spread.

Across 63 monthly books the best |IC t| is 1.96. That one is the *reversal* of the past
month's overnight return with earnings days removed, and at 17× turnover it nets to about 0.
Net Sharpe ranges from −0.63 to +0.38. The tug-of-war frequency has the wrong sign out of
sample (IC −0.011).

Date: 2026-12-02 · Asset class: us-large-cap · IS 2011-01 → 2017-12 / OOS 2018-01 →
2026-10 · 5 bp per side · 63 books.

Code: `code/us-large-cap/overnight-tug-of-war/` — `screen1.py` (11 signals × 3 books),
`screen2.py` (windows 21/63/126 × earnings-day removal × 5 signals).

## 1. Idea

* **Lou, Polk & Skouras (JFE 2019).** Overnight and intraday returns are earned by
  different clienteles. Each component persists on its own, the two offset each other, and
  momentum profits accrue overnight.
* **Akbas, Boehmer, Jiang & Koch (JFE 2022).** A month with many days of *positive
  overnight returns followed by negative daytime reversals* is an intense "tug of war".
  Daytime arbitrageurs over-correct persistent overnight buying pressure, so the stock earns
  higher returns next month.

Both are monthly cross-sectional signals built from daily open/close bars, which suits a
daily-bar book. The repo had only tested 5-day overnight *persistence* (Aboody et al.), in
`industry-residual-reversal`. That signal reversed.

## 2. Construction

* ON_t = open_t / close_{t−1} − 1 and ID_t = close_t / open_t − 1, on auto-adjusted OHLC.
  ON therefore includes dividends on ex-dates.
* Bars with |ON| or |ID| > 40 % are dropped.
* Stale opens (open = previous close) are 0.46 % of member-days. The median |ON| is
  0.24–0.66 % a year, with no structural break.
* Signals are taken at the month-end session over W bars. The book is sector-demeaned
  z-scores, quintile or linear dollar-neutral at gross 1, optionally beta-hedged with the EW
  member basket, held a month, net of 5 bp.

## 3. Results

### Screen 1 — W = 21 for the frequencies, 12 months for the momentum legs (`screen1.py`)

| signal | IC | IC t | IC IS / OOS | net Sharpe full / IS / OOS (linear) |
|---|---|---|---|---|
| NR frequency (ON>0 & ID<0), ABJK | −0.002 | −0.37 | 0.008 / −0.011 | −0.47 / −0.20 / −0.62 |
| abnormal NR (21 d − 252 d) | −0.000 | −0.07 | 0.008 / −0.007 | −0.44 / −0.23 / −0.56 |
| PR frequency (ON<0 & ID>0) | 0.010 | 1.60 | 0.000 / 0.018 | 0.04 / −0.17 / 0.14 |
| NR − PR | −0.006 | −0.97 | 0.006 / −0.016 | −0.55 / −0.42 / −0.64 |
| overnight 1 m | −0.011 | −1.27 | −0.003 / −0.017 | −0.45 / −0.60 / −0.44 |
| intraday 1 m | −0.001 | −0.15 | −0.013 / 0.008 | −0.18 / −0.45 / −0.07 |
| overnight − intraday 1 m | −0.002 | −0.26 | 0.010 / −0.012 | −0.20 / −0.07 / −0.27 |
| overnight 12 m (LPS) | 0.005 | 0.60 | 0.012 / −0.000 | 0.19 / 0.19 / 0.20 |
| overnight 12-1 m | 0.007 | 0.79 | 0.012 / 0.003 | 0.22 / 0.20 / 0.25 |
| intraday 12 m, beta-hedged | 0.007 | 0.56 | 0.002 / 0.010 | 0.29 / 0.29 / 0.30 |

### Screen 2 — longer windows, earnings days removed (`screen2.py`)

Removing the ±1-bar window around each earnings reaction bar strips information gaps from
the overnight series. It sharpens the *overnight reversal* (IC −0.018, t −1.96, IS −0.014 /
OOS −0.020), but that is the short-term reversal already documented as cost-bound in
`industry-residual-reversal`.

The best positive book is PR frequency over 63 bars, at 0.17 / −0.21 / 0.38. Its sign flips
between IS and OOS. At 126 bars every signal has |IC t| < 1.8.

## 4. Conclusion

The overnight/intraday clientele effects in these papers live in small, retail-heavy,
hard-to-arbitrage stocks. In the S&P 500, overnight returns weakly *reverse* at 1–3 months,
the opposite of the tug-of-war prediction, and the 12-month components carry no more than
ordinary momentum does. No configuration clears 0.4 net in both halves.
**Status: Failed.**
