# liquidity-premium-timing — ETH spot illiquidity (Amihud, Kyle λ, high-low spread) as a timer

*Spot-eth research, 2026-11-29. Code: `code/spot-eth/liquidity-premium-timing/`. Status:
**Failed**. Adds `data/ETHUSDT_liquidity_d.parquet` (daily liquidity measures from the 1m store)
and its builder.*

## 1. Idea

Amihud (2002) showed that market-wide illiquidity predicts higher expected returns in time
series: when it costs more to trade, holders demand a premium. For crypto, Bianchi, Babiak &
Dickerson (2022) tie returns to the price of liquidity provision. ETH has a full 1m tape with
taker-side volume, so three canonical measures can be built for every day since 2017. The
question was whether ETH's own illiquidity, relative to its history and beyond volatility, times
ETH.

None of the earlier spot-eth ideas measured price impact. `wiki-attention` used volume, trade
count and trade size as attention proxies, and `flush-rebound` used price shocks.

## 2. Data (`build_liquidity.py`)

Binance ETHUSDT 5m bars resampled from 1m. Row D uses only UTC day D and is known at D+1 00:00:

- **Amihud:** the median over 5m bars of |r| / quote volume. The median is used because
  zero-volume bars explode a mean.
- **Kyle λ:** the slope of 5m returns on signed taker dollar flow (2 × taker-buy quote volume −
  quote volume), with its R².
- **Corwin–Schultz spread:** from consecutive 1h highs and lows, daily mean.
- Also: quote volume, average trade size, daily taker imbalance, and RV from 5m returns.
- Days with fewer than 200 of the 288 5m bars are dropped (outages).

Every measure enters as the z-score of its log against its own trailing 90 or 365 days, because
illiquidity falls about 100× over the sample as volume grows. The sample is 2018-01 → 2026-11,
IS ≤ 2023 / OOS 2024+, at 10 bp/side.

## 3. Screen (exp01): 8 measures × 3 transforms × 5 horizons

Partial ICs control for the trend controls plus log RV (1d and 7d). Illiquidity and volatility
co-move, so the question is what illiquidity adds beyond vol.

- **The theory's sign shows up at short horizons, in both halves.** At 1–3 d, Amihud z365
  (partial t 1.4 / 1.1), Kyle λ z90 (2.3 / 1.8 at 3 d) and the CS spread z365 (2.2 / 1.3 at 1 d)
  are all positive. The IS→OOS rank correlation of the 24 partial t-stats is **+0.71 at 1 d** and
  +0.53 at 3 d, the most stable cross-feature structure seen in any spot-eth screen. It decays to
  +0.01 / −0.27 at 14 / 30 d.
- No single measure has |t| ≥ 2 OOS at 1–3 d.
- Volume, average trade size and taker imbalance carry nothing stable.

## 4. A-priori composite (exp02)

ILQ = the equal-weight mean of the three canonical measures' log z365. It was fixed before any
rule was run.

| | h1 | h2 | h3 | h7 | h14 |
|---|---|---|---|---|---|
| partial IC IS (t) | .037 (1.7) | .059 (2.2) | .058 (1.9) | .065 (1.7) | .067 (1.1) |
| partial IC OOS (t) | .050 (1.9) | .065 (1.9) | .069 (2.0) | .062 (1.5) | .080 (1.4) |

The yearly 1 d partial IC is positive in **9 of 9 years** (0.01–0.12). This is a real but tiny
illiquidity premium.

Rules (the TF on the same sample scores 1.09 / 1.08 / 1.11):

| rule | Full | IS | OOS | gross Full | MDD | ρ to TF |
|---|---|---|---|---|---|---|
| R1 long × vol while ILQ > 0 | 0.38 | 0.48 | 0.25 | 0.55 | −37 % | 0.30 |
| R2 same on 3 d mean | 0.36 | 0.59 | −0.00 | 0.43 | −41 % | 0.27 |
| R3 TF × clip(1 + 0.5 ILQ, 0, 1) | 1.07 | 1.06 | 1.08 | 1.16 | −35 % | 0.95 |
| **R4 max(TF, vol × 1{ILQ > 1})** | **1.16** | **1.11** | **1.26** | 1.22 | −39 % | 0.97 |
| R5 TF AND ILQ(3 d) > −0.5 | 1.00 | 0.87 | 1.24 | 1.06 | −34 % | 0.73 |

- The standalone premium is too short-lived for a 10 bp fee: R1 is 0.55 gross and 0.38 net.
- Only R4 ("provide liquidity in stress": add ETH on illiquidity spikes whatever the trend)
  lifts the TF in both halves.

## 5. Is R4 real? (exp03)

Neighbourhood: θ ∈ {0.5, 1, 1.5, 2} × {ILQ, 3 d mean} × size {1, 0.5}, plus the same rule on
placebos and on the single measures.

| signal in the R4 rule | median lift IS | median lift OOS | cells > 0 in both halves |
|---|---|---|---|
| ILQ composite | +0.00 | +0.05 | 25 % |
| ILQ 3 d mean | +0.00 | +0.00 | 25 % |
| ILQ residual on RV | +0.01 | +0.03 | 25 % |
| Amihud / Kyle / CS alone | +0.03 / −0.01 / −0.08 | −0.24 / +0.05 / −0.09 | 0 % |
| placebo: RV z365 | −0.03 | −0.26 | 25 % |
| placebo: \|1 d return\| z365 | −0.03 | −0.35 | 0 % |

- Illiquidity beats the volatility and big-move placebos. Buying on vol spikes destroys
  0.3 Sharpe OOS, while buying on illiquidity spikes is roughly neutral.
- But the lift is a threshold-specific +0.03 to +0.17 that vanishes at neighbouring θ.
- The stationary bootstrap of the a-priori cell's lift (θ = 1) gives mean +0.07, 90 % CI
  **[−0.04, +0.19]**, P(lift > 0) 0.85.

## 6. Verdict

**Failed.** ETH has a consistent but tiny illiquidity premium (1–3 d partial IC about +0.05,
positive every year), which is the cleanest cross-feature stability seen in a spot-eth screen.
It is too short-lived to trade at 10 bp, and as an overlay on the trend filter its lift is
indistinguishable from zero.

The one useful by-product is a negative one: if a sleeve ever adds "buy the stress" exposure,
key it on price impact (Kyle/Amihud) rather than on volatility or return size. The volatility
versions lose 0.26–0.35 Sharpe OOS.

Variants: 24 features × 5 horizons × raw/partial; composite at 5 horizons and by year; 5 rules;
36 R4 cells including placebos; 1 bootstrap.
