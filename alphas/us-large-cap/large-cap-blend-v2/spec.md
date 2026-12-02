# large-cap-blend-v2 — deployable spec

**Status: Working.** This is the deployed `large-cap-sleeve-blend` (v1) with one new
uncorrelated sleeve, **SEAS** (`return-seasonality`). Weight level, net of 5 bp per side:
**1.25 full / 2.03 IS / 0.90 OOS**. On the same data v1 makes 1.00 / 1.56 / 0.77.

Report: `past_research/us-large-cap/large-cap-blend-v2/2026-12-02_large_cap_blend_v2.md`.

| item | value |
|---|---|
| Instruments | S&P 500 point-in-time members (single stocks from the flat daily cache `data/<T>_d.parquet`), plus the EW-member beta-hedge basket inside RM/QVC/TXT. No ETF in the default spec. |
| Direction | long/short, market-neutral: β to the EW market ≈ 0, ρ to SPY 0.05, average net exposure +0.27 of capital |
| Weights | W = 0.418·RM + 2.266·QVC + 2.436·TXT + 1.107·REC + 0.752·SEAS. Each sleeve comes from its own `strategy.py` with defaults. Multipliers are fixed on 2011-17 vol only. |
| Leverage | average gross 4.36, **maximum 6.39**: cap gross at 6.4 |
| Rebalance | RM/QVC/TXT/SEAS at the close of the last NYSE session of each month (`trading_calendar.month_end_sessions`). REC on event days (S&P 500 addition effective dates). Hedges and RM vol scaling follow their own rules. Weights are netted across sleeves before trading. |
| Sizing | per sleeve: RM linear residual-momentum z, vol-managed to 10 %; QVC/TXT quintile or linear, beta-hedged, gross 1; REC 25 % per addition, sector-hedged; SEAS linear on the expected-earnings-month cohort, gross 1 |
| Bar / timezone | daily bars, NYSE close (16:00 ET). The signal is computed on the close of t and filled at that close; it earns t → t+1. |
| Cost assumption | 5 bp per side on Σ\|Δw\|; turnover 50.6× capital a year |
| Net stats, 5 bp | Sharpe 1.25 full / 2.03 IS / 0.90 OOS; CAGR 17.4 % (OOS 13.9 %); vol 13.6 %; max DD −20.6 % |
| Cost sensitivity | 2 bp: 1.36 / 0.99 OOS · 10 bp: 1.06 / 0.74 OOS |
| Data refresh | everything v1 needs (`fetch_sp500_changes.py`, prices, `fetch_actions.py`, `fetch_xbrl.py --refresh`, `fetch_filing_text.py --update`), plus `fetch_earnings.py` (earnings dates, at least quarterly). `data/SP500_close_pre2010.parquet` is static (`fetch_pre2010.py`). |
| Code | `code/us-large-cap/large-cap-blend-v2/strategy.py::blend_weights(X)`, `panel_inputs()` |

Deploy as a *replacement* for v1, not alongside it. Running both doubles the four shared
sleeves.

![blend v2](01_blend_v2.png)
