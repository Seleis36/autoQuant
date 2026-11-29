# eth-macro-event-drift — ETH's pre-announcement drift into FOMC, CPI and payrolls

*Spot-eth research, 2026-11-29. Code: `code/spot-eth/eth-macro-event-drift/`. Status: **Failed
(cost-bound)**.*

## 1. Idea

Lucca & Moench (2015) documented a pre-FOMC announcement drift in equities. The spot-btc study
`macro-event-premium` (2026-09-28) found a real, event-specific pre-release drift in BTC:
+26 bp over the 3 h before FOMC, CPI and payroll releases, beyond a same-clock-time placebo. It
was too small for a 20 bp round trip (best cell 0.44 full / 1.01 OOS).

ETH carries roughly 1.2–1.5× BTC's beta to macro risk, so the drift might be big enough here to
pay the fee. This is a **pre-registered port**:
- the BTC event calendar is imported unchanged (`spot-btc/macro-event-premium/events.py`:
  ALFRED vintage dates as release dates, plus the scheduled FOMC list);
- the hypothesis windows are the BTC ones, [T−1h, T), [T−3h, T) and [T−6h, T);
- post-release windows are descriptive only;
- the split is the spot-eth standing one (IS ≤ 2023 / OOS 2024+);
- the sample is 288 events (FOMC 14:00 ET, CPI and NFP 08:30 ET), 2017-09 → 2026-11.

## 2. Event study (exp01): event minus clock-time placebo

The placebo uses the same UTC window on the same weekday ±1 and ±2 weeks, dropping placebo days
that are themselves event days. All events pooled:

| window | ETH IS bp (t) | ETH OOS bp (t) | BTC IS bp (t) | BTC OOS bp (t) |
|---|---|---|---|---|
| [T−24h, T) | +47 (1.3) | −2 (−0.1) | +19 (0.6) | +4 (0.1) |
| [T−6h, T) | +16 (1.0) | +41 (2.5) | +8 (0.6) | +38 (3.1) |
| [T−3h, T) | +5 (0.4) | +36 (3.1) | +15 (1.5) | +26 (3.5) |
| [T−1h, T) | +18 (1.7) | **+28 (4.0)** | +14 (1.8) | +19 (4.0) |
| [T, T+1h) | +22 (1.6) | +8 (0.5) | +13 (1.2) | +14 (1.1) |
| [T, T+3h) | +12 (0.6) | −17 (−0.6) | +13 (0.8) | −16 (−0.8) |
| [T, T+24h) | +0 (0.0) | +16 (0.3) | −13 (−0.4) | −4 (−0.1) |

- **The last-hour drift replicates on ETH** in both halves (+18 / +28 bp, t 1.7 / 4.0). It is
  about 1.3–1.5× BTC's out of sample, as the beta argument predicted.
- Wider pre-release windows are strong OOS and weak IS.
- Post-release windows flip sign between halves, by type and in aggregate. Post-FOMC is
  +54 bp IS and −32 bp OOS.
- By type, OOS CPI is the strongest (3h +60 bp, t 3.9). This was not used for selection.

## 3. Costed trade (exp02): long ETH [T−k, T), flat at the print, 10 bp/side

The Sharpe is computed on the daily P&L with flat days included (ANN 365), at about 31 events a
year.

| k | gross bp/event | net bp/event | Full | IS | OOS | at 0 bp: Full / OOS |
|---|---|---|---|---|---|---|
| 1 h | 22 | 2 | 0.07 | −0.02 | 0.62 | 0.91 / 2.32 |
| 2 h | 21 | 1 | 0.04 | −0.16 | 1.02 | 0.97 / 2.52 |
| 3 h | 25 | 5 | 0.21 | 0.05 | 0.85 | 1.01 / 1.98 |
| **6 h** | 36 | **16** | **0.50** | **0.44** | **0.79** | 1.13 / 1.64 |
| 12 h | 45 | 25 | 0.47 | 0.59 | 0.11 | 0.84 / 0.64 |

- The trend gates (ETH > SMA40 at the prior close, or below it) do not help. Uptrend-only
  12 h scores 1.00 IS and 0.37 OOS, the same decay BTC showed.
- The live `eth-trend-filter` is long on 52 % of event days (average weight 0.35). In those
  cases it already earns the drift without paying the round trip.

## 4. Verdict

**Failed (cost-bound), as on BTC.** The pre-release drift is real and somewhat larger on ETH, but
it is a 20–36 bp per-event effect against a 20 bp round trip. The best a-priori cell (T−6h) nets
16 bp per event: 0.50 full / 0.44 IS / 0.79 OOS. At zero cost the same windows would be
1.0–1.1 full. The binding constraint is the fee, not the signal.

**Usable as execution guidance:**
- A sleeve that must buy ETH on a CPI, NFP or FOMC day should buy before T−1h.
- A sleeve that must sell should do so at or after the print.
- The live daily sleeves trade at 00:00 UTC, so this rarely binds.

Variants: 7 windows × 4 event types × 2 halves × 2 coins in the event study; 5 horizons × 2 costs
× 3 gates = 30 costed cells.
