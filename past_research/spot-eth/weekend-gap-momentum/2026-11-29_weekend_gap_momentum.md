# weekend-gap-momentum — does ETH's weekend move fill back, or carry into the new week?

*Spot-eth research, 2026-11-29. Code: `code/spot-eth/weekend-gap-momentum/`. Figures in this folder:
`equity.png`, `scatter_weekend_vs_6h.png`. Status: **Failed** (borderline: the in-sample effect is
real, but the out-of-sample result rests on 2 of 21 trades).*

## 1. Hypothesis and why it might work on ETH

CME crypto futures traded Sunday 17:00 to Friday 16:00 Chicago time until 2026-05-29. They went 24/7
on that date. Spot ETH keeps trading while CME is shut, so the CME chart shows a "gap" every Monday.
Trader folklore says the gap "fills": price returns to the Friday CME close during the week. A
rational version of the story is weekend illiquidity. TradFi desks, market makers and the CME basis
book are absent, so weekend moves happen on thin books and should partly reverse when weekday
liquidity returns.

The test was fixed before any return was computed. W is the log move from the Friday CME close
(21:00/22:00 UTC) to the Sunday CME reopen (22:00/23:00 UTC). Both are converted with the
America/Chicago DST rules. The question is whether W predicts the return from the reopen to +1h …
+120h and to the next Friday close. Gap-fill predicts a **negative** slope.

Two dates give built-in placebos:
- **Before 2021-02-08 there were no CME ETH futures.** If the effect is CME-specific, it should be
  absent in 2017-09 → 2021-02.
- **After 2026-05-29 there is no gap at all** (26 weekends so far).

Data: Binance ETHUSDT and BTCUSDT 1m bars, 2017-09 → 2026-11-27, with the price at t taken as the
close of the minute bar ending at t. The split is the asset class's standing one: IS ≤ 2023, OOS 2024+.
Costs are 10 bp per side.

## 2. Result 1 — no gap fill; the weekend move continues (exp01)

Slope of the forward return on W, with HAC t in brackets:

| era | n | f1h | f6h | f24h | f120h | to next Fri | next week on Wz (bp per σ) |
|---|---|---|---|---|---|---|---|
| pre-CME 2017-09..2021-02 | 180 | +0.02 (1.0) | +0.10 (2.0) | +0.08 (1.3) | +0.16 (0.8) | +0.15 (0.8) | +190 (1.8) |
| CME era 2021-02..2026-05 | 276 | −0.01 (−0.2) | +0.16 (1.9) | +0.02 (0.2) | +0.23 (1.1) | +0.24 (1.1) | +144 (1.7) |
| IS ≤ 2023 | 331 | +0.01 | +0.11 (2.4) | +0.10 (1.6) | +0.26 (1.5) | +0.26 (1.5) | +244 (2.8) |
| OOS 2024+ | 151 | +0.01 | +0.20 (1.5) | −0.11 (−0.8) | −0.08 (−0.4) | −0.08 (−0.4) | −0 (0.0) |

- **Every slope is positive or zero.** The gap does not fill. Its mechanical "fill rate" is high
  under any random walk, which is why the folklore survives. The conditional drift has the wrong
  sign for the folklore.
- The pre-CME era looks the same as the CME era, so nothing here is a CME mechanism.
- The weekly-horizon continuation (+244 bp per σ IS, t 2.8) is **gone OOS**. It is ETH's trend
  (cf. `upshock-continuation`, `eth-trend-filter`).
- **Control:** for 49-hour windows ending Tue/Wed/Thu 23:00 UTC, the slopes on the next 24h and
  120h are −0.03 and +0.07. ETH has no generic 2-day reversal either.
- BTC shows the same pattern, but weaker.

So the gap-fill hypothesis fails. What remains is the **first 6 hours after the reopen**: slope
+0.12 (t 2.8) full, positive in both eras and both halves.

## 3. Re-framing — is the 6-hour continuation weekend-specific? (exp02)

This is the same regression (trailing 49h → next 6h) for windows ending at 23:00 UTC on each
weekday. The weekday is the only thing that changes.

| window ends | pre-CME | CME era | IS | OOS | Full |
|---|---|---|---|---|---|
| Mon | +0.02 | −0.05 (−1.9) | −0.00 | −0.07 (−1.9) | −0.02 |
| Tue | +0.03 | −0.01 | +0.02 | −0.03 | +0.01 |
| Wed | +0.02 | −0.08 (−2.3) | −0.03 | −0.03 | −0.03 |
| Thu | −0.07 (−3.2) | −0.00 | −0.07 (−3.2) | +0.06 | −0.04 (−2.1) |
| Fri | +0.02 | −0.01 | +0.01 | +0.01 | +0.01 |
| Sat | +0.00 | −0.02 | +0.00 | −0.08 (−4.6) | −0.02 |
| **Sun** | **+0.08 (1.4)** | **+0.17 (2.7)** | **+0.10 (2.3)** | **+0.16 (1.6)** | **+0.12 (2.8)** |

Only the window ending at the start of the week (Sunday 23:00 UTC, Monday morning in Asia) shows
continuation. The other six days are zero or slightly reverting. The hypothesis was about the
weekend, so Sunday was the a-priori cell, and the six other days act as controls rather than
competitors.

The reading is that weekend news gets traded on thin books, and weekday participants keep
trading in its direction as the week opens. On BTC the effect exists only in the CME era (+0.11,
t 1.8) and is +0.03 overall.

## 4. Costed trades (exp03, exp04)

The rule enters at the reopen in the direction of W when |Wz| > θ, where Wz = W / (σ_1h,30d ×
√hours). It holds for h hours at 10 bp per side. P&L is booked on a daily calendar (ANN 365).
The grid has 30 cells: long-only / long-short × h ∈ {3, 6, 9, 12, 24} × θ ∈ {0, 0.5, 1}.

- **Long-only** has a median Sharpe of −0.06 full and −0.39 OOS. Every θ > 0 cell is negative
  OOS. The long leg does not work.
- **Long/short** has a median of 0.25 / 0.34 IS / 0.37 OOS. The θ = 1 row is the only strong
  one: h = 6 gives **1.02 full / 1.21 IS / 0.74 OOS**, h = 9 gives 0.95 / 1.16 / 0.64, and
  h = 12 gives 0.92 / 1.14 / 0.46.

The h = 6, θ = 1 long/short cell in detail:

| variant | trades | bp/trade | t (trades) | Full | IS | OOS | drop best 3 |
|---|---|---|---|---|---|---|---|
| long/short | 76 | +143 | 3.29 | 1.02 | 1.21 | 0.74 | 0.89 |
| long leg only | 44 | +64 | 1.51 | 0.49 | 0.66 | −0.32 | 0.19 |
| short leg only | 32 | +253 | 3.05 | 0.90 | 1.05 | 0.81 | 0.77 |
| continuous size clip(Wz, ±2)/2, no threshold | 481 | +16 | 2.18 | 0.71 | 0.77 | 0.66 | 0.44 |
| long/short at 20 bp/side | 76 | +123 | 2.83 | 0.89 | 1.07 | 0.64 | 0.70 |
| same rule on BTC | 55 | +60 | 1.39 | 0.45 | 0.38 | 0.67 | 0.14 |

Further checks on that cell:

- **Entry latency (exp06):** with entry delayed 1, 5, 15, 30 and 60 minutes after the reopen
  print, the Sharpe is 1.01 / 1.02 / 0.98 / 1.00 / 1.09 full. The signal does not depend on the
  reopen print itself.
- **Year by year:** the log P&L is positive in 10 of 10 calendar years (2026 barely, +0.2 %).
- **`strategy.py` on hourly bars (exp07):** 0.92 full / 1.02 IS / 0.74 OOS, CAGR 11 %, vol 12 %,
  MDD −12 %, 74 trades, average |exposure| 0.55 %. The truncation test found 0 of 40 cuts with
  a different weight history.
- **Correlation:** ρ 0.02 with the live `eth-trend-filter` and −0.00 with
  `options-expiry-drift`.
- **Deflated Sharpe at 40 trials:** 0.996 on the daily series. This number is flattering because
  the series is mostly zeros. At the event level, the t of 3.29 compares with an expected
  best-of-40 null max of about 2.7, so the margin is small.

## 5. Why it is Failed — the out-of-sample evidence is two trades

| split | trades | mean | median | hit | mean without best 3 |
|---|---|---|---|---|---|
| IS 2017-23 | 55 | +144 bp | **+124 bp** | 65 % | +97 bp |
| OOS 2024-26 | 21 | +142 bp | **−10 bp** | 43 % | **−30 bp** |

The OOS mean comes from two Sunday-night crashes, each of which the short leg caught:

- 2024-08-04, the yen-carry unwind: +16.4 %.
- 2025-02-02, the tariff weekend: +15.7 %.

The typical OOS trade lost money. In-sample the effect was broad: the median trade made 124 bp
and 65 % of trades won. Out of sample it became a tail bet.

That may well be the true mechanism (crash weekends continue into the Asian open). Still, 21
trades whose result depends on 2 of them cannot separate a mechanism from luck. On top of that,
the horizon (6h) was read off exp01 rather than fixed in advance, and the direction is the
opposite of the hypothesis tested.

Taken together, this is not enough to reserve capital. It also needs the sim book (the long leg
is negative OOS), and BTC replicates only weakly.

## 6. What would change the verdict

- **More weekends in the 24/7-CME era.** The mechanism was not CME-specific (the pre-2021 data
  shows it), so it should survive the switch. Re-run in 2027 with `strategy.py` unchanged.
- **A different job for it:** as a crash-continuation overlay, flattening the live trend filter
  for the 6 hours after a down-weekend with Wz < −1, the short leg has a useful sign. It was not
  tested here as an overlay because the TF is daily and is usually already flat after
  down-weekends.

## 7. Variants tried

About 45 configurations: 7 horizons × 6 eras in the event study; 7 weekday controls; 30 costed
grid cells; 3 legs; continuous sizing; a 20 bp cost case; BTC replication; 6 entry lags.

Files: `common.py` (calendar), `exp01_event_study.py`, `exp02_reopen_continuation.py`,
`exp03_trade_grid.py`, `exp04_legs_and_robustness.py`, `exp05_dsr_years.py`, `exp06_entry_lag.py`,
`exp07_validate_strategy.py`, `exp08_figures.py`, `strategy.py`. `strategy.py` is kept for a
re-test; it is not proposed for deployment.
