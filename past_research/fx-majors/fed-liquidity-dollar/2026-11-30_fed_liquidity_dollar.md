# Fed "net liquidity" → the dollar — Failed

**Asset class:** `fx-majors` · **Short name:** `fed-liquidity-dollar` · **Date:** 2026-11-30
**Status:** **Failed** (weak and not significant). Shorting the dollar against the
7-currency basket when Fed net liquidity is expanding scores **0.37 full / 0.38 IS /
0.36 OOS** on `=X` 2010-26 (t = 1.5). It is **−0.55** on H.10 2004-09. The QE-only
re-framing gives 0.37-0.39 with t 1.6-1.7 and is still negative on 2004-07. Adding it to
`cot-positioning` moves that book from 0.80 to 0.84.

## Idea

"Net liquidity" = Fed total assets − Treasury General Account − overnight reverse repo
(WALCL − WTREGEN − RRPONTSYD). It is a popular macro-desk and social-media liquidity
gauge. Growth in dollar reserves means more dollar funding supply and a lower dollar
convenience yield (Jiang, Krishnamurthy & Lustig 2021), so the dollar should weaken. The
rival view is that it is noise for FX, which is priced off rate expectations.

## Setup (`01_screen.py`, fixed before running)

* **H1 (basket):** take z(k-week change in the measure / total assets, 156 weeks). Short
  USD against an equal-weight basket of the 7 currencies with weight clip(z/2, ±1).
  Measure {NL, WALCL alone} × k {4, 13}.
* **H2 (relative QE, EURUSD):** z(Fed k-week log balance-sheet growth) − z(ECB weekly
  statement growth, FRED `ECBASSETSW`), long EUR, k {4, 13}.
* **Timing.** H.4.1 is the Wednesday level, released Thursday 16:30 ET. RRP is published
  the same day. A Wednesday value is used only from the Monday `=X` row 5 days later,
  which also covers the holiday weeks where release slips to Friday. The ECB statement
  (as of Friday, published Tuesday) is used from the Monday 10 days later.
* Weekly rebalance on the first `=X` row of the ISO week, 5 % vol (EWMA 126d, re-set
  weekly), measured 00:00 UTC half-spreads. Fed H.10 2004-09 at 1 bp (WALCL starts Dec 2002).

## Results

### 01 — screen (6 configurations)

| Spec | `=X` full | IS | OOS | t | MaxDD | Turn/yr | Cost bp/yr | H.10 04-09 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| H1 NL k4 | 0.33 | 0.42 | 0.22 | 1.26 | −18 % | 20 | 11 | −0.60 |
| **H1 NL k13** | **0.37** | 0.38 | 0.36 | 1.52 | −18 % | 10 | 5 | **−0.55** |
| H1 WALCL k4 | 0.15 | 0.20 | 0.08 | 0.66 | −15 % | 11 | 6 | −0.57 |
| H1 WALCL k13 | 0.13 | 0.20 | 0.02 | 0.54 | −13 % | 3 | 2 | −0.54 |
| H2 Fed−ECB k4 (EURUSD) | 0.18 | 0.45 | −0.20 | 0.79 | −18 % | 12 | 2 | −0.70 |
| H2 Fed−ECB k13 | 0.10 | 0.50 | −0.47 | 0.46 | −18 % | 4 | 1 | −0.64 |

The total balance sheet alone (WALCL) is weak. TGA and RRP swings carry most of the
2010-26 signal. Relative QE against the ECB works in 2010-19 only.

### 02 — re-framings (`02_qe_only.py`, 3 configurations, declared after 01)

In Sep-Dec 2008 the balance sheet doubled through emergency lending and dollar swap
lines. That was a response to a dollar *shortage*, and the dollar rallied, which is what
sinks H.10 2004-09. Re-framing: measure liquidity from **securities held outright**
(WSHOSHO, i.e. QE/QT, the policy-chosen reserve supply) instead of total assets.

| Spec | `=X` full | IS | OOS | t | MaxDD | Turn/yr | H.10 04-09 | H.10 04-07 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| R1 QE-NL k4 | 0.39 | 0.39 | 0.38 | 1.67 | −14 % | 20 | −0.22 | −0.67 |
| R1 QE-NL k13 | 0.37 | 0.34 | 0.40 | 1.61 | −17 % | 10 | −0.14 | −0.49 |
| R2 NL k13, flat when VIX > 30 | 0.38 | 0.36 | 0.41 | 1.68 | −12 % | 12 | −0.32 | −0.23 |

R1 k13 diagnostics: ρ with `cot-positioning` −0.06, ρ with a plain short-USD basket
−0.17. Equal-risk blend with COT: **0.84 / 0.98 / 0.69** vs COT alone 0.80 / 0.91 / 0.64.
Per-year Sharpe swings between −1.9 (2010) and +1.8 (2023), with 7 of 17 years negative.

## Why it fails

* The effect is the same size IS and OOS (≈ 0.37) but never significant (t ≤ 1.7), and
  7 of 17 years lose.
* There is no pre-2010 validation. Before 2008 the balance sheet barely moved, so the
  z-scored signal trades TGA noise at full size and loses (−0.5 to −0.7 on 2004-07). In
  2008 the relationship has the opposite sign. The mechanism needs a reserve-abundant
  regime, so there are only 17 years of one regime to judge it on.
* It is popular, transparent and weekly. Whatever premium exists is small next to
  dollar volatility.

## Variants tried

6 (01) + 3 (02) = **9 configurations**. The best is 0.39 full (R1 k4). It is recorded as
a possible small, uncorrelated blend sleeve (+0.04 on COT), not as a strategy.

## Files

`code/fx-majors/fed-liquidity-dollar/01_screen.py`, `02_qe_only.py`, and CSV outputs.
New FRED caches: `WALCL WTREGEN RRPONTSYD WRESBAL WSHOSHO WSHOMCB SWPT ECBASSETSW
JPNASSETS`. No alpha spec.
