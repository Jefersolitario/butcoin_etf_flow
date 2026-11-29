# Pre-registration: copying US spot Bitcoin ETF flows

Written 29 Nov 2026, after the flow audit (`logs/a1_audit_flows.txt`) and before any return is computed in this study.

What was already known when this was written (so it is not blind):
- Published summaries: DWF Labs (Oct 2026): flow correlates 0.54 with the prior five-day return, 0.41 same day, 0.09 next day, 0.03 next five days. A GitHub note (azusayamaguchi, data to 2026-10-13): raw flow does not predict, "residual flow" does (t 3.43). Lim (SSRN, to Apr 2025): flows predict the next day (t 3.12). Fabus et al. (SSRN): lagged flows predict returns only marginally once timestamps are aligned.
- Bitcoin fell from about 77,000 to about 59,000 USD in November 2026 during a run of outflow days. So the last 31 days are known to favour "copy".

## Data
- Flows: Farside daily table, US$m, per fund and total. 2024-01-11 to 2026-10-14 from a GitHub snapshot (692 rows); 2026-10-15 to 2026-11-27 transcribed from a site that republishes Farside (31 rows), row sums checked.
- Price: Bitstamp BTC/USD 1-minute candles (public GitHub mirror). Price "at time T" = close of the minute ending at T.
- Trading calendar = the dates in the flow table.

## Clocks
- Day t's flow covers the US session of day t; NAV is struck at 16:00 New York time (ET).
- The flow is published after the close: funds report through the evening, IBIT often last. Evidence collected: one tracker scraped at 23:29 ET on 27 Nov 2026 still had no IBIT figure (total -61.8 against a final -389.0).
- **E1, tradeable (primary):** enter at 09:30 ET on the calendar day after day t (Saturday for a Friday flow). Exit for a horizon of h trading days: 09:30 ET on the calendar day after trading day t+h.
- **E0, not tradeable (secondary):** enter at 16:00 ET on day t, exit 16:00 ET on day t+h. The flow is not public at E0. E0 is the convention of the published papers and the ceiling for any "know the flow early" version.
- Latency ladder (descriptive): entry at 16:00 ET + 0, 2, 4, 6, 8, 10, 12 hours and at E1, all exiting at 16:00 ET on day t+1.

## Signals (all known once day t's table is complete)
- `flow_z`: total net flow of day t divided by the standard deviation of the total over the previous 60 trading days (t-60 to t-1, at least 20).
- `flow_sign`: sign of the total net flow.
- `resid_z`: residual flow, the published recipe: expanding-window OLS of flow on the returns of day t, t-1, t-2, t-3 (16:00 to 16:00 ET) and the flows of t-1, t-2, t-3, fitted on days before t, at least 120 observations; out-of-sample residual divided by the same trailing standard deviation as `flow_z`.
- `flow5_z`: sum of the total over days t-4 to t, divided by the standard deviation of that 5-day sum over the previous 60 trading days.

## Tests
- Descriptive (answers "what is the correlation"): Pearson and Spearman correlation of day t's total flow with the 16:00-to-16:00 ET return of days t-5 to t+5, and with the prior and next five-day return. Regression of flow on same-day and lagged returns.
- **Primary family, 12 tests:** 4 signals x horizons of 1, 5 and 10 trading days, entry E1. OLS of the forward log return on the signal, Newey-West errors (lags = max(5, 2h)).
- **Secondary family, 12 tests:** the same at E0.
- The p-value that counts: time-shift placebo. The signal series is rotated against the return series by every shift from 20 to n-20 days; p = share of shifts with |t| at least as large as observed (two-sided).
- Multiple testing: Benjamini-Hochberg at 10% within each family.

## Copy rules (entry E1, 10 bps a side on every change of position, 1,000 USD constant notional)
- `R1 sign`: position = sign of the latest total flow, re-set every trading day.
- `R2 resid`: position = sign of the latest residual flow.
- `R3 trend5`: position = sign of the latest 5-day flow sum.
- `R4 big`: after a day with |flow_z| above 1, hold its direction for 5 trading days (the latest such day wins); flat otherwise.
- Long/short is primary, long/flat secondary. So 4 primary and 4 secondary rules.
- Reported: Sharpe (annualised, sqrt 252 on per-trading-day periods), annual return on notional, max drawdown, trades, share of time in the market; buy-and-hold on the same grid; placebo p from rotating the position series (costs included) by every shift from 20 to n-20; the same rules at E0 as the latency-free ceiling; Sharpe at 5 and 20 bps.
- Funding on perpetuals and borrow costs are not modelled.

## Samples
- Headline: all days, 2024-01-11 to 2026-11-27.
- Splits (reported, same sign required for a grade): cash-creation regime (to 2025-07-28) and in-kind regime (from 2025-07-29); calendar years 2024, 2025, 2026.
- Robustness: without the 31 transcribed days.

## Grade rule
- **Supported:** at least one primary test survives Benjamini-Hochberg with a slope in the copy direction, and a primary rule has Sharpe of 1 or more after costs with placebo p below 0.05, and that rule's Sharpe is positive in both regimes.
- **Lead:** a primary test with placebo p below 0.05 in the copy direction and the same sign in both regimes, or a primary rule with placebo p below 0.05 and positive Sharpe in both regimes, without meeting "supported".
- **None:** otherwise.
- Paper strategy on the dashboard only if "supported".

## Fixed in advance about the intraday version
The intraday ("estimate today's flow before it is published") version is pursued only if the E0 ceiling shows an effect that E1 loses: a secondary test surviving Benjamini-Hochberg in the copy direction, or an E0 rule with Sharpe of 1 or more and placebo p below 0.05.
