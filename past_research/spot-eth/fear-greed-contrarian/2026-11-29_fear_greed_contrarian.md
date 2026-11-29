# fear-greed-contrarian — the Crypto Fear & Greed Index as an ETH timer

*Spot-eth research, 2026-11-29. Code: `code/spot-eth/fear-greed-contrarian/`. Status: **Failed**.
Adds `data/FEARGREED_d.parquet` (alternative.me, daily 2018-02-01 →, keyless) and its fetcher.*

## 1. Idea

"Be greedy when others are fearful." The alternative.me Crypto Fear & Greed Index is the most
widely quoted retail sentiment gauge in crypto. It is built from:
- BTC volatility (25 %);
- momentum and volume (25 %);
- social media (15 %);
- surveys (15 %, paused);
- BTC dominance (10 %);
- Google Trends (10 %).

The contrarian hypothesis was that extreme fear marks capitulation and good forward returns,
and extreme greed marks froth. The test was whether the index adds anything to ETH's own trend.
Kimchi froth and Wikipedia attention, its nearest relatives here, did not.

Alignment: the value stamped D is published around 00:00 UTC on D. It is used one day late, on
bar D (D+1 00:00), with lag 0 as a check; lag 0 gives the same conclusions. Four missing days
are forward-filled. The sample runs 2018-02-15 → 2026-11, IS ≤ 2023 / OOS 2024+, at
10 bp/side.

## 2. Screen (exp01): 7 features × 5 horizons, raw and partial on trend controls

| feature | raw t h7 IS / OOS | partial t h7 IS / OOS | partial t h30 IS / OOS |
|---|---|---|---|
| level | +2.3 / +1.1 | +2.2 / +0.8 | +2.7 / +0.4 |
| z vs 365 d | +2.0 / +1.4 | +1.5 / +0.8 | +2.0 / +0.9 |
| z vs 90 d | +1.3 / +1.8 | +0.2 / +0.8 | −0.2 / +0.3 |
| 7 d change | +1.5 / +0.2 | +0.9 / −0.2 | −0.4 / +0.5 |
| extreme fear (≤ 20) | +0.0 / +0.1 | +0.4 / +0.7 | +0.4 / +1.3 |
| extreme greed (≥ 80) | +1.4 / +0.0 | +1.3 / −0.4 | +2.0 / −1.1 |
| days in extreme fear (30 d) | +0.7 / +1.1 | +0.6 / +0.8 | −0.5 / +0.1 |

- **The sign is momentum, not contrarian.** Greed predicts higher ETH returns. Extreme greed
  has a positive IC IS, and extreme fear has none in either half.
- In sample, the level even adds to ETH's own trend (partial t +2.2 to +2.7). Out of sample
  it is +0.4 to +0.9. The pattern is the same as `wiki-attention`: a 2018–21 retail-cycle
  effect that has decayed.

## 3. Rules

Contrarian forms (a priori, exp01). The live TF on the same sample scores 1.07 / 1.05 / 1.11.

| rule | Full | IS | OOS | MDD | ρ to TF |
|---|---|---|---|---|---|
| R1 long × vol while F&G ≤ 25 | −0.08 | −0.10 | −0.02 | −46 % | 0.09 |
| R2 TF, flat while F&G ≥ 80 | 0.97 | 0.87 | 1.19 | −48 % | 0.93 |
| R3 TF OR buy extreme fear (≤ 20) | 0.92 | 0.90 | 0.94 | −56 % | 0.91 |
| R4 TF × clip((100 − F&G)/50, 0, 1) | 0.78 | 0.63 | 1.13 | −46 % | 0.93 |
| R5 TF, flat while F&G ≤ 25 (momentum sign) | 1.02 | 1.06 | 0.95 | −56 % | 0.97 |

Buying fear loses money. The greed veto costs 0.18 Sharpe IS and adds 0.08 OOS, which is
sign-unstable.

Re-framing with the momentum reading (exp02), the full family is shown:

| rule | Full | IS | OOS | alpha t vs TF IS / OOS |
|---|---|---|---|---|
| long × vol while F&G > 40 / 50 / 60 | 0.93 / 0.95 / 1.25 | 1.24 / 1.23 / 1.53 | 0.38 / 0.44 / 0.81 | 1.5 / 1.6 / 2.8 → −1.2 / −0.7 / +0.3 |
| TF AND F&G > 40 / 50 / 60 | 1.14 / 1.12 / 1.28 | 1.26 / 1.29 / 1.56 | 0.90 / 0.75 / 0.71 | — |
| long × vol while z365 > 0 | 1.12 | 1.33 | 0.73 | 1.95 → −0.13 |
| TF AND z365 > 0 | 1.13 | 1.28 | 0.81 | — |
| TF OR F&G > 60 | 1.09 | 1.04 | 1.17 | −0.02 → 0.68 |

Every momentum gate lifts IS by +0.2 to +0.5 and lowers OOS by 0.2 to 0.4 against the TF's
1.11. The alpha t versus the TF collapses from 1.5–2.8 IS to −1.2…+0.3 OOS.

## 4. Verdict

**Failed.**
- The contrarian thesis has the wrong sign in this market.
- The momentum reading was a genuine in-sample add-on to ETH's trend (partial IC t +2.7 at
  30 d), but it did not survive 2024–26.
- The index is mostly BTC volatility and momentum, plus retail attention whose information
  content decayed after 2021, the same fate as `wiki-attention` and `kimchi-froth`.

Variants: 7 features × 5 horizons × raw/partial × 2 lags; 5 contrarian rules; 10 momentum-reading
rules.
