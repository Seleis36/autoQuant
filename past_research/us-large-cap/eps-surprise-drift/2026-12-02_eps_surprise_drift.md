# eps-surprise-drift — post-announcement drift on the consensus EPS surprise

**Status: Failed.** Yahoo's per-print consensus estimate and actual EPS
(`SP500_earnings_dates.parquet`, 99.6 % populated from 2010) give an analyst-based SUE. I
built three versions:
* the percentage surprise;
* the price-scaled surprise;
* the price-scaled surprise *minus the firm's own habitual beat*.

None drifts reliably after the reaction bar. The top-minus-bottom-three-decile spread over
21 days is +8 to +9 bp in 2010-17 (t < 1) and +46 to +57 bp in 2018-26 (t 2.2–3.9). An
effect that appears only out of sample cannot be selected on in-sample data. Every tradeable
book with point-in-time thresholds earns −0.12 to +0.18 net full Sharpe and is negative or
≈ 0 in-sample.

Date: 2026-12-02 · Asset class: us-large-cap · 27,854 prints 2010-2026 · IS ≤ 2017 / OOS ≥
2018 · 5 bp per side · 12 books.

Code: `code/us-large-cap/eps-surprise-drift/` — `event_study.py` (events, decile profiles),
`screen1.py` (PIT books).

## 1. Idea

Post-earnings-announcement drift is strongest on *analyst-based* surprises (Livnat &
Mendenhall 2006), i.e. actual minus consensus, scaled by price. The repo's
`earnings-event-drift` conditioned PEAD on the *price reaction* and found none. The consensus
surprise has a different information set.

Firms manage expectations, so 70–80 % of S&P 500 prints beat and the median surprise is
+4–5 %. The firm-demeaned version ("dm") therefore asks whether a firm beat by *more than it
usually does*.

## 2. Construction

* **Prints.** De-duplicated at 45 days. The reaction bar is the same session for pre-open
  prints and the next session for after-close prints. The firm must be a member on the
  reaction bar.
* **Surprise measures:**
  * `pct` = (act − est) / |est|, clipped at ±100 %;
  * `px` = (act − est) / raw price on the bar before the reaction, where the raw price is the
    adjusted close with Yahoo's dividend factor and later splits undone;
  * `dm` = `px` minus the firm's mean `px` over its previous 8 prints (at least 4).
* **Event study.** Deciles within the calendar quarter, descriptive only, since a
  within-quarter rank uses later prints.
* **Tradeable versions:**
  * *PIT percentile*: rank against all prints of the trailing 252 sessions before the
    reaction bar (≥ 500 prints).
  * (a) *Monthly book*: names with a print in the last 42 or 63 sessions, score = PIT
    percentile − 0.5, sector-demeaned, linear, gross 1.
  * (b) *Event book*: long if PIT percentile ≥ 0.7, short if ≤ 0.3, 1 % of capital per
    event from the reaction close, held 21 or 42 bars, sector-hedged.

## 3. Results

### Decile profile (sector-residual bp; reaction = 2-day window ending on the reaction bar)

| `px` decile | 1 | 2 | 3 | 5 | 6 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|
| reaction | −285 | −188 | −95 | +18 | +36 | +112 | +161 | +218 |
| post (0, +21] | −17 | −8 | −21 | −0 | −6 | −2 | +23 | **+42** |
| post (0, +63] | −6 | −16 | −15 | −10 | −28 | −15 | +16 | **+68** |

The reaction is strongly monotonic. Post-reaction drift appears only in the top decile, and
the bottom deciles do not continue down.

### Top-3 minus bottom-3 deciles, per quarter

| measure | IS (0,21] bp (t) | OOS (0,21] bp (t) | IS (0,63] | OOS (0,63] |
|---|---|---|---|---|
| pct | +9 (0.6) | +46 (2.2) | +23 (1.0) | +63 (1.7) |
| px | +8 (0.5) | +53 (2.2) | +4 (0.2) | +51 (1.1) |
| dm | +9 (0.8) | **+57 (3.9)** | −4 (−0.2) | +50 (1.6) |

### Tradeable books (`screen1.py`, net of 5 bp)

| book | full | IS | OOS | gross | turnover |
|---|---|---|---|---|---|
| monthly px H42 / H63 | −0.05 / 0.08 | −0.44 / −0.18 | 0.18 / 0.22 | 0.29 / 0.22 | 15 / 6 |
| monthly dm H42 / H63 | 0.03 / −0.08 | −0.18 / −0.29 | 0.15 / 0.04 | 0.38 / 0.08 | 14 / 6 |
| monthly pct H42 / H63 | 0.08 / 0.18 | −0.25 / 0.12 | 0.29 / 0.22 | 0.43 / 0.33 | 15 / 6 |
| event px K21 / K42 | −0.03 / −0.01 | −0.32 / 0.12 | 0.11 / −0.07 | 0.58 / 0.40 | 32 |
| event dm K21 / K42 | 0.06 / 0.00 | −0.44 / −0.23 | 0.29 / 0.10 | **0.71** / 0.45 | 30 |
| event pct K21 / K42 | −0.12 / 0.04 | −0.32 / 0.08 | −0.03 / 0.02 | 0.51 / 0.46 | 32 |

The event books' gross Sharpe (0.4–0.7) is consumed by the round trip plus the sector hedge,
about 20 bp per event-leg, against an edge of ~25 bp per leg in the good years.

## 4. Conclusion

In S&P 500 names, consensus-surprise drift is not a stable effect. It was absent in 2010-17
and has shown up since 2018, mostly as continuation of the *top* decile. Under the
fixed-in-advance split, an IS-selected configuration would have been rejected, and none of
the 12 books is positive in both halves above 0.15.

The 2018+ top-decile drift is worth re-testing in a few years. For now it is a regime
observation, not a deployable edge. **Status: Failed.**
