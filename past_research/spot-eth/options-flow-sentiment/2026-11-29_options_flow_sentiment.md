# options-flow-sentiment — Deribit ETH option order flow and trade-implied skew as an ETH timer

*Spot-eth research, 2026-11-29. Code: `code/spot-eth/options-flow-sentiment/`. Status: **Failed**.
New data: every Deribit ETH option trade since the 2019-03 launch, and a daily feature file.*

## 1. Idea

Most ETH option open interest sits on Deribit. In equities, option order flow and the shape of the
smile predict stock returns:
- Pan & Poteshman (2006): buyer-initiated put/call volume.
- Xing, Zhang & Zhao (2010): the implied-volatility smirk.
- Cremers & Weinbaum (2010): the call-put implied-vol spread.

The story is that informed or levered traders act in options first. The spot-eth lesson so far is
that ETH-native information mostly re-expresses ETH's own trend. Option flow is a different crowd
from spot buyers and perp traders, and it had not been tested here.

## 2. Data (new)

- **Raw trades:** `fetch_deribit_options.py` pulls every ETH option trade from the keyless
  endpoint `history.deribit.com/api/v2/public/get_last_trades_by_currency_and_time` (1,000 per
  page, ascending, de-duplicated on trade_id). The result is **16.6 M trades, 2019-03-21 →
  2026-11-29**. It is stored on the tick disk at
  `data/ticks/deribit/options/ETH/<YYYY-MM>.parquet` (274 MB, zstd). Each trade has its time,
  instrument, premium, mark price, **trade IV**, index price, **taker side**, size and a block
  flag. A full pull takes about 25 minutes. Re-runs only fetch the current and previous month.
- **Daily features:** `build_features.py` writes `data/DERIBIT_ETH_OPTFLOW_d.parquet`. Row D is
  built only from trades in UTC day D, so it is observable at D+1 00:00, the same instant Binance
  daily bar D closes. Per trade, it computes BS delta and vega from the trade's own IV
  (S = index, r = 0). Daily features:
  - put/call volume and **buyer-initiated put share** (Pan–Poteshman without the open/close tag);
  - net call and net put buying;
  - **taker net delta bought / |delta| traded** (`dflow`), and the same by size bucket (< $10k,
    $10–50k, $50–250k, ≥ $250k notional, block trades);
  - net premium and net vega bought;
  - short-dated OTM call buying ("lottery") and OTM put buying ("crash");
  - trade-implied ATM IV, **25Δ risk reversal** (calls Δ 0.15–0.35 vs puts −0.35…−0.15,
    7–60 d), short-dated RR, and the ATM term slope.
- **Activity was thin early:** 76 k trades in 2019, 0.44 M in 2020, then 2–3.4 M a year. The
  block share is 0.01 (2019) → 0.23–0.30 from 2022. Trade-based features are noisier before 2021.

The sample is 2019-04 → 2026-11, with the standing split IS ≤ 2023 / OOS 2024+.

## 3. Screen (exp01) — 22 features × {raw, 7d mean, 7d mean z-scored on 180 d} × h ∈ {1, 3, 7, 14} d

Spearman IC with HAC t, raw and **partial** on `evalkit.trend_controls` (past 1–60 d returns,
SMA40 state, RV20).

**Selection rule (written into the script before it ran):** a feature is a candidate only if its
partial IC has |t| ≥ 2 IS at some horizon. Its sign is then fixed from IS and it is read OOS at
the same horizon.

Results:
- **10 (feature, horizon) candidates.** 7 keep their sign OOS; **0 reach |t| ≥ 2 OOS**.
- The rank correlation of partial t-stats between IS and OOS is +0.41 / +0.34 / +0.33 / +0.32
  at 1 / 3 / 7 / 14 d. That is mild consistency across the whole panel, better than the
  on-chain studies (negative), but no single feature is strong.
- **Skew (`rr25`, `iv_skew_rel`):** IS partial t +2.0–2.5 at 7–14 d (calls rich → higher
  returns, a sentiment-momentum sign). OOS t +0.1–0.5. It faded.
- **Pan–Poteshman put share, total put/call, net premium, vega flow, lottery calls, crash puts,
  term slope, ATM IV:** all |t| < 2 IS. Put/call has the textbook sign only OOS (h1 t −2.0/−2.3).
- **Aggregate taker delta flow (`dflow`):** nothing in either half (|t| ≤ 1.3).
- **The one consistent pattern:** `dflow_small_z180` (non-block trades < $250k), partial IC
  **−0.13 at 14 d, t −2.6 IS / −1.9 OOS**. It is contrarian: when retail-sized option takers
  have been net buying delta, ETH underperforms over the next two weeks.

## 4. Re-framing — retail-sized option flow (exp02)

Neighbourhood: size bucket × smoothing {3, 7, 14} × z window {90, 180, 365} at h = 7 and 14
(54 cells). Partial-IC t at h = 14:

| bucket | IS: share of cells < 0 | OOS: share < 0 | IS t range | OOS t range |
|---|---|---|---|---|
| < $10k | 100 % | 22 % | −1.0 … −1.5 | −0.3 … +1.7 |
| $10–50k | 100 % | 100 % | −2.1 … −2.9 | −0.5 … −2.3 |
| $50–250k | 100 % | 100 % | −1.2 … −2.3 | −0.2 … −3.0 |
| < $250k | 100 % | 100 % | −2.1 … −2.6 | −0.5 … −2.9 |
| ≥ $250k | 0 % | 78 % | +1.0 … +1.9 | −0.6 … +0.2 |
| block | 0 % | 11 % | +1.1 … +1.8 | −0.0 … +1.2 |

This is a clean structural picture. Mid-sized ($10k–$250k) option takers are contrarian
indicators in both halves at 14 d. Large and block takers lean the right way IS, but not
reliably. The smallest tickets carry nothing.

## 5. Can it be traded? (exp02, exp03)

Four a-priori rule forms were evaluated over the whole 18-cell family (buckets {10–50k, 50–250k,
< 250k} × smoothing {7, 14} × z window {90, 180, 365}). Family medians are reported, not a picked
cell. All costs are 10 bp/side. The live trend filter on the same 2019-04+ sample scores
**1.24 full / 1.31 IS / 1.11 OOS**.

| rule (family median) | Full | IS | OOS | MDD | cells beating TF in both halves |
|---|---|---|---|---|---|
| veto: TF, flat while retail z > +1 | 1.22 | 1.36 | 1.08 | −49 % | 17 % |
| tilt: TF × clip(1 − z/2, 0, 1) | 1.27 | 1.39 | 1.09 | −43 % | 28 % |
| L/S timer: −clip(z, ±1) × inverse-vol (sim) | 0.29 | 0.57 | −0.10 | −52 % | — |
| TF − 0.5 × L/S timer | 1.30 | 1.46 | 0.96 | −45 % | 28 % |

Standalone long/flat gates (exp02: long × vol while z < 0) score 0.0–0.7 full and −0.5…+0.4 OOS,
against a vol-scaled buy & hold at 0.74 / 1.12 / 0.13.

**None of the forms adds to the trend filter.** OOS lift is negative for the family median in
every form. The best L/S cells are $10–50k with 14 d smoothing (IS 1.0–1.25), and they are
−0.27…+0.28 OOS.

The partial IC is real, but it is a 14-day rank effect of about −0.13 on overlapping returns
after six trend controls. Once the trend filter has taken its share, there is not enough left
to pay for a timing rule.

## 6. Verdict

**Failed.** Deribit ETH option flow and trade-implied skew do not time ETH beyond its own trend:
- 0 of 10 pre-registered candidates hold OOS;
- skew faded;
- the one structurally consistent signal (contrarian mid-size option delta flow, 100 % of cells
  negative in both halves) does not survive conversion into a rule, with family-median OOS lift
  ≤ 0 in all four forms.

Variants evaluated: 66 features × 4 horizons × 2 (raw/partial) in the screen; 54 neighbourhood
cells; 9 standalone and gated rules; 4 rule forms × 18 cells = 72 rule backtests.

**Left for the next researcher:**
- The trade archive is a reusable asset. Every Deribit ETH option trade with IV and taker side
  is cached, and the fetcher can pull BTC by changing `currency=`.
- Open questions it can answer that this study did not try:
  - dealer gamma positioning (signed open interest needs open/close inference);
  - intraday flow at 1–4 h horizons around large block prints;
  - the cross-asset question of whether ETH option flow leads alt-coin spot.
- The retail-contrarian structure matches the perp-crowding results (`spot-btc/perp-crowding`,
  `crypto-perps/retail-crowding-xs`). A composite retail-crowd index (perp L/S account ratio +
  mid-size option delta flow) is the most natural extension.
