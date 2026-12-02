# earnings-date-delay — shorting S&P 500 firms that report later than expected

**Status: Failed.** Johnson & So (2018) find that firms which push back their earnings date
deliver worse news. The point-in-time version tested here needs only the *absence* of a
print: a firm that has not reported by its expected date plus a grace period is short until
its reaction bar.

In S&P 500 names this earns −7 to +9 bp per event (quarterly t ≤ 1.9). In-sample and
out-of-sample signs disagree, and every sector-hedged short book is negative net (−0.24 to
−0.76). Reaction-day returns do tilt the Johnson-So way: −12 bp for 3–7 days late and −21 bp
for 8–14 days late. That is an order of magnitude below the paper's 260 bp and below one
round trip.

Date: 2026-12-02 · Asset class: us-large-cap · events 2011-2026 · IS ≤ 2017 / OOS ≥ 2018 ·
5 bp per side · 12 event cells plus 6 books.

Code: `code/us-large-cap/earnings-date-delay/` — `edd_common.py` (event construction),
`event_study.py`, `screen2.py`.

## 1. Idea

Johnson & So, "Time Will Tell" (JFQA 2018), use Wall Street Horizon's calendar of *date
revisions*. Firms that delay their announcement relative to the expected date report worse
news. Firms that advance it beat delayers by ~260 bp in the following month, and equity
prices absorb the scheduling information only at the announcement itself. Delays are
voluntary, and managers delay bad news.

There is no historical scheduling calendar, so this test uses a trigger that is
point-in-time by construction. On the first session at or after *expected date + grace*,
if the firm has not reported, it is late. That needs no knowledge of the actual date.

## 2. Construction (`edd_common.py`)

* **Prints.** Prints come from `data/SP500_earnings_dates.parquet`. Prints < 45 days apart
  are de-duplicated. The reaction bar follows the Yahoo hour: AMC (≥ 16 h) maps to the next
  session, otherwise the same session.
* **Same-quarter expectation.**
  * expected_k = D_{k−4} + 364 days, so the weekday is preserved.
  * This needs a regular cadence: 330 ≤ D_k − D_{k−4} ≤ 400 days, and the previous print
    more than 21 days before the expectation.
  * It yields 27,066 events.
  * Delay quantiles (days): 1 % −8, 10 % −1, median 0, 90 % +7, 99 % +13. Most delays are
    exact one-week calendar shifts.
* **Spacing expectation** (re-framing): D_{k−1} plus the median of the three previous
  inter-print gaps.
* **Trade.** Short the late firm from the trigger close to the reaction bar + h. Returns
  are sector-residual (event study) or a sector-hedged book at 1 % of capital per event.

## 3. Results

### Reaction and post returns by delay, all prints (sector-residual, bp)

| delay (days) | N | reaction day | (0, +5] | (0, +21] |
|---|---|---|---|---|
| ≤ −15 | 47 | +90 | +123 | +62 |
| −14 … −8 | 225 | +38 | −8 | +42 |
| −7 … −3 | 1,249 | +6 | −17 | −10 |
| −2 … +2 | 19,177 | −0 | +0 | +2 |
| +3 … +7 | 5,399 | **−12** | −1 | −3 |
| +8 … +14 | 842 | **−21** | +3 | +17 |
| ≥ +15 | 127 | +26 | +26 | +45 |

The direction is right for moderate shifts. The size is 10–20 bp, against a 10 bp round trip
plus the hedge. Large shifts are too few to trade, and their signs are mixed.

### PIT trigger trades (`event_study.py`, `screen2.py`)

| expectation | grace | events | CAR trigger → reaction+1 (bp) | t (quarterly) | IS / OOS bp | sector-hedged short book, net full / IS / OOS |
|---|---|---|---|---|---|---|
| same quarter | 0 | 10,097 | −4.5 | 0.1 | −12 / +1 | |
| same quarter | 2 | 6,549 | −7.0 | −1.9 | −19 / +1 | −0.33 / 0.07 / −0.56 |
| same quarter | 3 | 5,866 | −4.8 | −1.5 | −19 / +4 | |
| same quarter | 5 | 4,696 | −4.7 | −1.4 | −14 / +1 | −0.37 / −0.11 / −0.52 |
| same quarter | 7 | 967 | +19.6 | 0.4 | +12 / +25 | |
| same quarter | 10 | 494 | +8.9 | 0.0 | −1 / +14 | −0.24 / −0.11 / −0.31 |
| spacing | 2 / 5 / 10 | 7,561 / 6,159 / 2,946 | +5.2 / +8.0 / +0.5 | ≤ 1.2 | | −0.70 / −0.76 / −0.36 full |

## 4. Conclusion

* In large caps the delay signal is weak. The market has known the scheduled date for
  weeks by the time the absence of a print becomes observable, which leaves nothing for a
  PIT trigger.
* The small in-sample effect (−19 bp) vanished after 2018 (+1 bp).
* Wall Street Horizon's revision-date data, which the paper relies on, is not available
  free.

**Status: Failed.**
