# peer-connected-momentum — do correlation peers' returns lead a stock's own?

**Status: Failed.** Each S&P 500 member gets its 10 or 25 most correlated peers, measured
on 2-year market-residual daily returns at each month-end, either all peers or other-sector
peers only. The peers' past returns do **not** lead the stock:
* peer 1-month return: IC −0.002…+0.002;
* peer 12-1 momentum: IC −0.008…−0.004;
* peer 3-month return: IC +0.003.

The only real signal is weekly *peer-minus-own*. Its IC is 0.016 (t 4.6), IS 0.016 and OOS
0.016. That is pairs-style short-term reversal: gross Sharpe 0.81, net −0.30 at 72× turnover,
the same cost wall as `industry-residual-reversal`. Across 36 books the net Sharpe tops out
at 0.06.

Date: 2026-12-02 · Asset class: us-large-cap · 2012-01 → 2026-10 (the peers need a 2-year
window) · IS ≤ 2017 / OOS ≥ 2018 · 5 bp per side.

Code: `code/us-large-cap/peer-connected-momentum/` — `peers.py` (monthly peer sets,
`peers_{10,25}_{all,xsec}.pkl`), `screen1.py`, `screen2.py`.

## 1. Idea

* **Connected-firm momentum.** Cohen & Frazzini (customer-supplier), Menzly & Ozbas
  (industry links), and Ali & Hirshleifer (2020), who unify the momentum spillovers through
  shared analyst coverage. Investors with limited attention are slow to carry news across
  economically linked firms, so the returns of linked firms lead.
* **Chen, Chen, Chen & Li (2019).** A stock that lagged its 50 most correlated peers last
  month out-performs next month. Their "pairs" profit splits into own reversal plus peer
  momentum.

Return correlation is the only linkage measure available free for 2010-2026. Restricting
peers to *other* sectors targets cross-industry links (suppliers, customers) that sector
neutralisation would not remove.

## 2. Construction

* **Peers.** At each month-end session, the trailing 504 sessions of daily returns minus
  β × EW member market (members with ≥ 80 % coverage). Standardised correlations, top K = 10
  or 25, all sectors or other sectors only. Point-in-time: the window ends at t.
* **Signals.** Equal-weight peer averages of:
  * the past-21-session return (`peer_1m`);
  * the same minus the own 21-session return (`peer_m_own`);
  * the 12-1 return (`peer_12_1`).
* **Books.** Sector-demeaned z-scores, linear or quintile, optional EW beta hedge, held a
  month, net of 5 bp.

## 3. Results

### Screen 1 (`screen1.py`, 30 books)

| signal | K / scope | IC | IC t | IC IS / OOS | net full / IS / OOS (linear) |
|---|---|---|---|---|---|
| peer 1 m | 10 all | −0.002 | −0.13 | 0.009 / −0.009 | −0.09 / 0.27 / −0.21 |
| peer 1 m | 25 all | −0.000 | −0.01 | 0.010 / −0.007 | −0.09 / 0.18 / −0.18 |
| peer 1 m | 10 other-sector | 0.002 | 0.16 | 0.017 / −0.009 | −0.14 / 0.16 / −0.25 |
| peer − own 1 m | 10 all | 0.006 | 0.83 | 0.016 / −0.001 | −0.06 / 0.15 / −0.15 |
| peer − own 1 m | 10 other-sector | 0.008 | 1.12 | 0.021 / 0.000 | −0.07 / 0.16 / −0.16 (quintile 0.06 / 0.25 / −0.01) |
| peer − own 1 m | 25 all | 0.008 | 1.10 | 0.015 / 0.003 | −0.04 / 0.04 / −0.08 |
| peer 12-1 | 10 / 25 all | −0.004 / −0.008 | −0.3 / −0.6 | | −0.01 / −0.07 full |

The 2012-17 ICs are weakly positive (0.009–0.021) and the 2018+ ICs are ≤ 0.003 or
negative, so what little there was has gone.

### Screen 2 — re-framings (`screen2.py`)

| variant | IC | IC t | IC IS / OOS | gross | net full / IS / OOS | turnover |
|---|---|---|---|---|---|---|
| weekly: peer 5 d → next 5 d, 5 tranches | −0.008 | −1.35 | 0.005 / −0.017 | −0.19 | −0.88 | 71 |
| **weekly: peer − own 5 d** | **0.016** | **4.57** | 0.016 / 0.016 | **0.81** | −0.30 / −0.57 / −0.22 | 73 |
| peer 3 m | 0.003 | 0.20 | | 0.13 | 0.05 / 0.16 / 0.02 | 10 |
| peer − own 3 m | 0.003 | 0.32 | | 0.15 | 0.03 / 0.09 / −0.00 | 10 |
| peer 1 m, tight-peer half (252 d ρ to peer basket > median) | −0.002 | −0.13 | 0.019 / −0.014 | −0.04 | −0.16 | 17 |
| peer − own 1 m, tight-peer half | 0.005 | 0.54 | | 0.13 | −0.10 | 16 |

Peers' weekly moves, if anything, *reverse* (OOS IC −0.017). All of the weekly
peer-minus-own IC comes from the own-return leg, i.e. idiosyncratic reversal measured
against a better benchmark than the sector. Its gross Sharpe (0.81) matches sector-residual
5-day reversal (0.84) and dies on the same 10 bp round trip.

## 4. Conclusion

There is no lead-lag spillover among S&P 500 correlation peers after 2012. Large-cap news
crosses linked names within the day, which fits the literature's finding that spillovers are
strongest in small, thinly covered firms. Peer-relative reversal is real but cost-bound.

**Status: Failed.** Variants: 36 books plus 4 × 177 monthly peer sets.
