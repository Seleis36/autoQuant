# return-seasonality — sleeve spec (earnings-month seasonal composite)

**Status: Failed standalone, blend sleeve only.** Net 0.81 full / 1.34 IS / 0.46 OOS at
5 bp. Report: `past_research/us-large-cap/return-seasonality/2026-12-02_return_seasonality.md`.

| item | value |
|---|---|
| Universe | S&P 500 point-in-time members (`panel.load_panel`), whose expected earnings month is next month: they announced in that calendar month one year earlier |
| Signal | z(smo 6–20 y) − z(smo 1–5 y), each sector-demeaned. smo(a..b) = mean return in calendar month t+1 over years a..b back, minus the mean of the other months of those years |
| Book | linear dollar-neutral on the score, gross 1, no beta hedge |
| Rebalance | close of the last NYSE session of each month (`trading_calendar.month_end_sessions`), held to the next month-end |
| Fill / timing | at the close the signal is computed on; weights at close t earn t → t+1 |
| Cost assumption | 5 bp per side on Σ\|Δw\| (turnover 24× a year at gross 1) |
| Avg names / gross / net | 136 / 1.0 / 0.0; 25–300 names depending on the reporting cycle |
| Stats (net, 5 bp) | Sharpe 0.81 full / 1.34 IS / 0.46 OOS, CAGR 5.0 %, vol 6.3 %, max DD −12.4 % |
| Inputs | `data/<T>_d.parquet` (panel), `data/SP500_close_pre2010.parquet` (`fetch_pre2010.py`, static), `data/SP500_earnings_dates.parquet` (`fetch_earnings.py`, refresh quarterly) |
| Code | `code/us-large-cap/return-seasonality/strategy.py::seasonal_weights(X)`, `panel_inputs()` |

![seasonality](01_seasonality.png)
