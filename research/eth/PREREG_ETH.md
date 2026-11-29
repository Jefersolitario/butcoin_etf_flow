# Pre-registration: does the Bitcoin weekend result repeat on Ether ETFs?

Written 29 Nov 2026 before any Ether ETF flow or Ether price was fetched for this study.

## Why
The Bitcoin study (`REPORT.md`, section 12) found that the copy-the-flow result sits in the holding periods that
contain a weekend or a holiday: +69.5 bps in the direction of the last flow (t 2.46, 157 periods), against +7.8 bps
(t 0.76) on ordinary 24-hour periods. That split was found by looking. Ether ETFs give a second sample.

## Data
- Flows: Farside's daily table for the US spot Ether ETFs, US$m, all funds and the total, from the first day (July 2024).
- Price: Bitstamp ETH/USD 30-minute candles. Price at time T = close of the candle that ends at T.
- Bitcoin flows and prices as in the Bitcoin study, for the comparisons below.

## Clock (the same as the Bitcoin study)
- Entry: 09:30 New York time on the calendar day after flow day t. A period runs from one entry to the next.
- A period is "long" if it lasts more than 30 hours (a weekend or a holiday falls inside it), otherwise "ordinary".

## The one test that counts
On long periods: the mean of sign(Ether ETF total flow of day t) x log return of Ether over the period.
- Days with a total of exactly zero are dropped.
- p-value: the flow signs are shuffled among the long periods 20,000 times; one-sided share of shuffles with a mean
  at least as large.
- **Replicates:** mean above zero and p below 0.05.
- **Same sign, not significant:** mean above zero and p of 0.05 or more.
- **Does not replicate:** mean at or below zero.

## Reported without a grade
1. The same mean on ordinary periods (the Bitcoin finding says about zero).
2. The wait alone: entry to 09:30 New York time of the next session.
3. By calendar year.
4. Rules R1 (sign of the last flow) and R3 (sign of the 5-day flow sum) on Ether, long/short, 10 bps a side,
   split by kind of period, with the rotation placebo of the Bitcoin study.
5. Independence from Bitcoin, because Ether's weekends move with Bitcoin's and the two flow series move together:
   - the long-period return of Ether minus Bitcoin's, in the direction of the Ether flow;
   - long periods on which the Ether flow sign and the Bitcoin flow sign differ: which one did Ether follow;
   - the Bitcoin result recomputed on the Ether window only.

## Known before the test
- The Bitcoin numbers above. Ether's November 2026 fall and its run of ETF outflows are public knowledge.
- Power is low. With about 120 long periods and Ether more volatile than Bitcoin, an effect of the Bitcoin size
  would reach p below 0.05 roughly half of the time. A "same sign, not significant" result will not reject the
  Bitcoin finding, and "replicates" will not prove it, because the two samples are not independent.

## Amendment, 29 Nov 2026, before any Ether data was read
The inputs named above cannot be reached. Changes, all fixed before looking at the data:
- **Flows:** the monthly Ether tables of a site that republishes Farside (the same site whose Bitcoin tables matched
  the Bitcoin snapshot on 975 of 975 cells), read with a page-reading tool. Totals only; each month's rows are
  checked against the fund columns where the page gives them.
- **Price:** Coinbase ETH-USD hourly candles from a public GitHub collection. Price at T = close of the candle that
  ends at T.
- **Entry:** 10:00 New York time instead of 09:30, the first full hour after it, because the candles are hourly.
  "Next session" for the wait leg is 10:00 New York time of the next flow day.
- **Bitcoin for the comparisons:** recomputed on the same 10:00 clock from the Bitstamp minute data.
Everything else stands, including the one test that counts and its three possible grades.
