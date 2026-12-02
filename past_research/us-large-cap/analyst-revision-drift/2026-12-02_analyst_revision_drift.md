# analyst-revision-drift — sell-side rating and price-target revisions in S&P 500 names

**Status: Failed.** Analyst actions are priced on the day they are stamped. After the
stamped day there is no drift: upgrades earn −0.2 bp over 21 days and downgrades +7 bp, both
t ≈ 0.4. Nineteen month-end consensus signals (rating level, buy share, price-target upside,
dispersion, revision breadth, price-target momentum, coverage) have monthly rank-IC t-stats
between −1.0 and +1.9. Their net book Sharpe ratios range from −0.6 to +0.4. The best
re-framing was a beta-hedged coverage book, at 0.26 full / −0.47 IS / 0.57 OOS. That book is
just size, and its in-sample sign is the wrong one.

Date: 2026-12-02 · Asset class: us-large-cap · Sample 2012-07 → 2026-10 (the analyst
history starts in 2012) · IS 2012-07 → 2017-12 / OOS 2018-01 → 2026-10, the split fixed in
advance as in every us-large-cap cycle · 5 bp per side · ~50 configurations.

Code: `code/us-large-cap/analyst-revision-drift/`
* `event_study.py` checks the timestamp timezone.
* `event_profile.py` measures event-time drift by action type.
* `features.py` builds the month-end consensus state.
* `screen1.py` runs IC and quintile books.
* `screen2.py` runs the re-framings.
* `figures.py` draws the figures.

New data: `code/us-large-cap/shared/fetch_analyst_actions.py` writes
`data/SP500_analyst_actions.parquet`.

## 1. Idea and literature

Sell-side recommendation changes and target-price revisions are classic sources of
post-event drift: Womack (1996); Jegadeesh, Kim, Krische & Lee (2004) on consensus changes;
Brav & Lehavy (2003) on target prices. If investors under-react to the *flow* of revisions,
net upgrades and price-target momentum over the last 1–3 months should predict the next
month's relative returns. Later work is mixed. Post-2003 drift is hard to find (CFA Digest
2016). Price targets predict returns only when the analyst claims under-valuation (2022,
*Rev. Acc. Studies*). Engelberg et al. find price-target-implied returns predict in the
*opposite* direction to anomaly signals. This repo had never used analyst data.

## 2. Data — `fetch_analyst_actions.py`

`yfinance.Ticker.upgrades_downgrades` (Yahoo `upgradeDowngradeHistory`) returns every broker
action with a timestamp, firm, from/to grade, action (up / down / init / main / reit) and,
from 2012, current and prior price targets.
* **200,420 actions on 619 of the 646 priced panel names.** The 27 empty names are delisted
  or recycled symbols such as BMC, EMC, STI and TIE.
* Up/down counts are stable at ~1,000–1,400 a year each. Price-target "maintain" actions jump
  from ~4k a year to ~20k a year after 2020 because vendor coverage grew. Signals are
  therefore built as ratios or within-date ranks, never as raw counts.
* **Timezone check** (`event_study.py`). Hours cluster at 10–13 h, which is 06–09 ET if the
  stamps are UTC, i.e. pre-market. For every hour bucket, the signed sector-residual
  reaction falls on the session of the stamp's date (+131 to +217 bp). The following session
  is ≤ 6 bp. So the stamp date is the information date, and the hour is unreliable after the
  close.
* **Convention:** the stamp is converted UTC → ET. An action is tradeable at the close of
  its ET day if stamped before 15:30 ET, otherwise at the next session's close. Since day +1
  carries ≤ 6 bp, a one-day error here costs almost nothing.
* **Point-in-time caveats:**
  * The history is what Yahoo serves today. Delisted names have none, the same survivorship
    as the price panel.
  * Price targets are on the share basis of their own date. Converting them to the
    evaluation date's raw basis takes the split factors in `SP500_actions.parquet`, and the
    raw price is the adjusted close with Yahoo's dividend factor undone.

## 3. Event profile — `event_profile.py`

Sector-residual simple returns, in bp. Day 0 is the first session whose close follows the
action, and entry is at the day-0 close. Events are de-duplicated per ticker-day and
category, and the t-stats use monthly means.

| category | N | (−21,−1] | day 0 | (0,1] | (0,5] | (0,21] | t | IS / OOS (0,21] | (0,63] |
|---|---|---|---|---|---|---|---|---|---|
| upgrade | 13,121 | +31 | **+129** | +3 | +6 | −0 | 0.4 | −7 / +3 | −3 |
| downgrade | 12,687 | −93 | **−150** | −4 | +0 | +7 | 0.4 | +12 / +4 | +20 |
| initiation at Buy | 5,746 | +26 | +50 | +5 | +5 | **+28** | 2.0 | +14 / +36 | +17 |
| initiation at Sell | 661 | −72 | −88 | −6 | −16 | +8 | −0.1 | −50 / +45 | +43 |
| PT raise (maintain) | 46,720 | **+287** | +29 | 0 | 0 | +5 | −0.1 | +3 / +6 | +14 |
| PT cut (maintain) | 30,404 | **−333** | −36 | −1 | +4 | +5 | −0.3 | +1 / +5 | +11 |
| PT raise > 10 % | 15,725 | +538 | +52 | +2 | +9 | +25 | 1.1 | +22 / +26 | +80 |
| PT cut > 10 % | 10,900 | −560 | −54 | +2 | +12 | +32 | −0.6 | −1 / +37 | +83 |

* Rating changes are absorbed on day 0, with no continuation in either direction.
* Price-target revisions **chase price**: raises follow a +287 bp month and cuts a −333 bp
  month.
* Big revisions in *both* directions are followed by +80 bp over 63 days. Direction plays
  no part, so this is the beta of high-volatility names in a rising market, not information.
* Initiations at Buy are the only category with t ≈ 2.

![event profile and IC](figures/01_event_profile_ic.png)

## 4. Month-end consensus signals — `features.py`, `screen1.py`

At each month-end session, every (ticker, broker) pair contributes its latest rating (≤ 365
days old) and latest price target (≤ 180 days old, split-converted to the date's raw basis).
Flows are counted over the trailing 63 sessions. Signals are sector-demeaned z-scores over
members with ≥ 3 rating brokers. The book is a quintile long/short at gross 1, held one
month, net of 5 bp.

| signal | IC | IC t | IC IS / OOS | net Sharpe full / IS / OOS |
|---|---|---|---|---|
| buy share (consensus level) | 0.013 | 1.87 | 0.016 / 0.011 | 0.03 / −0.09 / 0.07 |
| mean rating score | 0.011 | 1.66 | 0.013 / 0.010 | 0.10 / 0.02 / 0.14 |
| PT momentum 1 m | 0.008 | 1.00 | 0.002 / 0.011 | −0.12 / −0.39 / −0.04 |
| PT upside (median PT / price) | 0.011 | 0.96 | 0.022 / 0.004 | 0.00 / 0.24 / −0.07 |
| PT momentum 3 m | 0.006 | 0.52 | 0.000 / 0.009 | −0.01 / −0.02 / −0.00 |
| PT dispersion | 0.004 | 0.40 | 0.008 / 0.001 | 0.22 / 0.24 / 0.22 |
| Δ rating score 3 m | 0.002 | 0.39 | 0.008 / −0.002 | −0.34 / 0.31 / −0.62 |
| net revisions 63 d (up − down) / brokers | 0.001 | 0.13 | 0.002 / −0.000 | −0.15 / 0.16 / −0.29 |
| mean PT revision 63 d | 0.001 | 0.08 | 0.001 / 0.001 | −0.02 / −0.17 / 0.03 |
| coverage (# brokers) | −0.002 | −0.31 | −0.014 / 0.006 | 0.28 / −0.58 / 0.64 |
| … 9 more (counts, intensity, sell share) | | \|t\| ≤ 1 | | ≤ 0.33 |

Nothing reaches t = 2.

## 5. Re-framings — `screen2.py`

| variant | net full / IS / OOS |
|---|---|
| beta-hedged (EW members) linear / quintile: buy share, score, PT upside, PT momentum 3 m | −0.14 … +0.18 |
| beta-hedged coverage, quintile | 0.26 / −0.47 / 0.57 (size; sign flips IS → OOS) |
| initiation-at-Buy event book, long 1 %/event, sector-hedged, hold 5 / 21 / 42 | −0.63 / **0.21** / 0.09 full |
| upgrade event book (long), hold 5 / 21 / 42 | −0.80 / −0.46 / −0.19 |
| downgrade event book (short), hold 5 / 21 / 42 | −1.13 / −0.62 / −0.44 |
| residual momentum, all names (beta-hedged, no vol scaling) | 0.42 / 0.22 / 0.51 |
| residual momentum, only names whose 3 m PT momentum agrees | 0.36 / 0.24 / 0.42 |

* Using revisions as a confirmation filter *lowers* residual momentum's Sharpe.
* The initiation drift (+28 bp over 21 d) gets to 0.58 gross Sharpe. It is gone after costs,
  because each event costs the round trip plus the sector hedge.

## 6. Conclusion

In S&P 500 names after 2012, sell-side information is incorporated on the day of
publication, which fits the post-2003 literature. The revision *flow* does not predict the
next month, and neither does the consensus *level* or the target-price upside. Analysts chase
price: target-price changes follow ±3 % months. The data store is still useful as a control,
e.g. coverage as a size and attention proxy, and for event-day exclusion.
**Status: Failed.**

Variants: 9 event categories × 6 windows (descriptive), 19 signal books (screen 1), 21 books
(screen 2), so ~40 tradeable configurations. None reached net 0.3 full.
