# Copying US spot Bitcoin ETF flows: correlation with price, and a backtest

**Status (29 Nov 2026, reviewed the same day at the owner's request):** daily study finished. **Grade by the rule fixed in advance: supported.** Paper trading starts on 30 Nov 2026 from `Jefersolitario/butcoin_etf_flow`, role `monitor`; a pull request adds it to the dashboard. The Ether test came back "same sign, not significant": it gives the Bitcoin result no independent support (section 13). No independent reviewer has run on this study; the session that ran it reviewed its own work (section 12).

**Correction after the review (section 12).** The code, the clocks and the data held up: no look-ahead, and an event-by-event rebuild reproduces the profit within 2%. Several statements in the first version of this document did not, and they are corrected in place below:
- The effect is **not a daily one. It sits in the periods that contain a weekend or a holiday** (22% of periods, 79% to 96% of the rules' profit). On ordinary 24-hour days the tradeable drift is +8 bps (t 0.8), about the size of the costs.
- "The next 24 hours" was wrong: after a Friday flow the position is held 72 to 96 hours.
- The mechanism offered (the next session's flow moving the price) is not supported: the next US session contributes about 1 bp.
- "Price leads flow by a day" is about half an accounting lag: IBIT's number is dated a day after the activity it describes.
- The "buy-and-hold 0.40" line was a 1,000 USD long re-set every day, not a buy-and-hold. A real buy-and-hold made +13.5% in total.
- Under the dashboard's own Sharpe definition the 5-day rule reads 1.2, not 1.34, and the sign rule 0.8, not 0.93.
- "The whole effect is the first day" was wrong for the 5-day rule.

The grade is unchanged, because the rule was fixed in advance and none of its inputs was wrong. What changed is what the result is: a weekend effect resting on 157 periods, strongest in 2024. A paper trade needs about two years to confirm or reject it.

**The idea tested.** Trackers publish the daily net flow of the US spot Bitcoin ETFs. Buy Bitcoin after inflow days, sell or short after outflow days. The owner chose: Bitcoin only, free data, the daily version first, the intraday "front-run the number" version only if the daily one shows something, and a paper strategy if a rule clears a Sharpe of 1 after costs.

**Where the files are.** The paper trader is on `main` of https://github.com/Jefersolitario/butcoin_etf_flow. The study's scripts, pre-registrations, results and this report are archived on that repository's `research` branch.

Research only. No orders, no keys.

## 1. Verdict

**Flows mostly move with price on the same day. After the flow is published there is a drift in its direction, and almost all of the part that can be traded falls in periods that contain a weekend or a holiday.**

- **Correlation.** Day t's net flow against Bitcoin's return (16:00 to 16:00 New York time): day before 0.40, same day 0.42, next day 0.09, two to five days later 0.00. Against the prior five sessions 0.39, against the next five 0.05.
- **Price and flow.** In the table as published, a 1% rise is matched by about +50 million USD of flow the same day and another +50 million the next day (t 12 and 11). *Corrected:* about half of the "next day" part is dating. IBIT's number (46% of all flow) follows the previous day's return (0.39) far more than the same day's (0.18); the other funds are the reverse (0.22 and 0.48). With IBIT moved back one day, the correlations are 0.26 with the day before and 0.51 with the same day (section 12.3).
- **The tradeable part.** Entering at 09:30 New York time the morning after (IBIT's number was posted 7 to 10 hours earlier on the five days that could be timed), the period until the next entry returned +0.19% on average after inflow days and -0.19% after outflow days (all days: +0.04%). *Corrected:* that period is 24 hours after a Monday-to-Thursday flow and 72 to 96 hours after a Friday or pre-holiday flow. In the flow's direction: +8 bps on the 545 ordinary periods (t 0.8) and +70 bps on the 157 long ones (t 2.5). Regression: +0.20% per standard deviation of flow, t 2.38, placebo p 0.012. Two of the 12 pre-registered tests survive false-discovery control, and all 12 slopes point in the copy direction.
- **Rules after 10 bps a side** (long/short, 1,000 USD, Feb 2024 to Nov 2026): sign of the day's flow, Sharpe 0.93; sign of the 5-day flow sum, Sharpe 1.34 (placebo p 0.008, positive in both creation regimes); a 1,000 USD long re-set daily 0.40. *Corrected:* booked per UTC day and annualised with 365 days, as the dashboard does, they read 0.78 to 0.83, 1.20 to 1.23 and 0.32; a real buy-and-hold of 1,000 USD made 135 USD in total (Sharpe 0.07).
- **It is not price momentum.** The same rules built on price returns instead of flows give a Sharpe between -0.30 and 0.56. When the 5-day flow and the 5-day price disagreed (171 days), the flow rule made 359 USD and the price rule lost 549.
- **A full day of delay is fatal, a few hours are not.** Enter one trading day later and the daily rules lose money (Sharpe -0.54 and -0.83) and the 5-day rule falls to 0.47. *Corrected:* that is because a late long/short rule sits on the wrong side for a day and uses Friday's flow only on Tuesday. Moving the 5-day rule's clock anywhere between 20:00 the same evening and 16:00 the next day leaves its Sharpe between 1.11 and 1.52.

How much to believe the 1.34 (all post hoc, section 6):
- It is the best of four rules and sits on a local peak: 3-day and 7-day sums give 0.51 and 0.68. The median over eight windows from 1 to 20 days is 0.81. Expect something near 0.8, not 1.3.
- 10 days out of 698 made 59% of the profit. Without them the Sharpe is 0.61.
- 2025 lost money (-51 USD on 1,000). 2024 and 2026 carry it.
- *Added by the review:* 7 of its 10 best periods contain a weekend or a holiday. The flow's direction was right on 51.7% of all periods (chance 50.4%); the profit is in the size of a minority of moves, not in how often it is right.
- The sample is 2.8 years: one long rise and one fall. A block bootstrap puts the Sharpe between 0.42 and 2.28 (90%), with a 28% chance that it is below 1.
- These are the same days the published studies used, so this is not an independent confirmation of them. What is new: the effect survives a realistic entry time and costs, and it holds in the 396 days after the first paper's sample ended (t 2.11).

## 2. What others have found

Summarised from abstracts and summaries; not re-checked beyond the comparison in section 4.1.

| Source | What it tested | Result |
|---|---|---|
| [DWF Labs, Oct 2026](https://www.tokenpost.com/news/investing/38721) | 694 trading days to 16 Oct 2026, prices at 16:00 New York | Flow correlates 0.54 with the prior five sessions, 0.41 same day, 0.09 next day, 0.03 with the next five. Conclusion: flows confirm moves, they do not predict them. |
| [Lim, SSRN 6592830](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6592830) | Five largest funds, Jan 2024 to Apr 2025, 313 days | 53 bps same-day return per 100 million USD of flow; flows predict the next day (t 3.12); feedback runs both ways. |
| [Fabus et al., SSRN 7545019](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7545019) | Timestamp alignment, cash-creation regime to 28 Jul 2025 | Pairing flows with the UTC-day return overstates the link because the UTC day contains the US session. Aligned: lagged returns predict flows, lagged flows predict returns only marginally. |
| [Residual-flow note, GitHub, Oct 2026](https://github.com/azusayamaguchi/btc-etf-residual-flow) | 686 days to 13 Oct 2026, Coinbase hourly prices | Raw flow explains 0.9% of the next day's return. The part of the flow not explained by price ("residual") predicts it: +0.17% per 100 million USD, t 3.43, about half overnight and half in the next US session. |

None of them enters after the flow is published or charges costs. All measure from 16:00 New York time on the flow day, when the number is not yet public.

## 3. Data and audit

| Item | Finding |
|---|---|
| Flows | Farside daily table, US$m, 12 funds and total. 2024-01-11 to 2026-10-14 from the GitHub snapshot in the residual-flow note's repository (692 days). 2026-10-15 to 2026-11-27: 31 days transcribed with a page-reading tool from a site that republishes Farside. 723 trading days in all. |
| Row sums | Funds add up to the Total on all 723 days. |
| Transcribed days | 24 of the 31 totals match a second site. The other 7 pass the row-sum check; two of their IBIT figures match Farside's own posts. |
| Revisions | Totals in a copy published by 4 May 2025 against the Oct 2026 snapshot: 328 days in common, **zero changes**. This covers final values only. Same-night provisional values are not recorded anywhere reachable. |
| Publication time | Funds report after the close; IBIT is usually last. One tracker scraped at 23:29 New York time on 27 Nov 2026 still showed -61.8 for a day that ended at -389.0, because IBIT (-327.2) was missing. *Corrected in the review:* the exact time of five Farside posts of IBIT's number (28 Sep to 19 Oct 2026) was decoded from the post ids: 23:45, 23:46, 00:57, 00:59 and 02:12 New York time, which is 7.8 to 10.2 hours after the cut-off and 7.3 to 9.7 hours before the 09:30 entry. The stamps shown next to those posts mix time zones, which is why they could not be read before. |
| Second source | Added in the review: 75 days in four months (Sep 2025, Mar 2026, Jul 2026, 1 to 14 Oct 2026) from a site that republishes Farside, 975 cells, **zero differences** from the snapshot. |
| Price | Bitstamp BTC/USD 1-minute candles from a public GitHub mirror updated daily: no missing minutes, 1.7% of minutes without a trade, longest gap 192 minutes (7 Dec 2024, a Saturday). Against the daily closes stored in `fear-greed-strategy`: median gap 5.5 bps, daily-return correlation 0.997. |
| Not reachable | Farside itself (it refuses automated reads from here), intraday ETF prices and volumes, fund premiums to NAV. |

The flow series: mean +71 million USD a day, standard deviation 343, positive on 58% of days, same sign as the day before on 69% of days (autocorrelation 0.54). IBIT is 46% of all flow by absolute size.

## 4. Method (fixed in `PREREG.md` before any return was computed)

- **Clocks.** Day t's flow belongs to the US session of day t; NAV is struck at 16:00 New York time (ET).
  - **E1, tradeable (primary):** enter at 09:30 ET on the calendar day after day t (Saturday for a Friday flow). A position from day t's table is held until 09:30 ET on the calendar day after trading day t+1, when the next table decides.
  - **E0, not tradeable (secondary):** 16:00 ET on day t, the convention of the papers. It is the ceiling for any version that knows the flow early.
- **Signals:** the day's total flow in units of its own trailing 60-day standard deviation (`flow_z`); its sign; the residual flow of the published recipe, out of sample (`resid_z`); the 5-day flow sum (`flow5_z`).
- **Primary family, 12 tests:** 4 signals x 1, 5 and 10 trading days, entry E1. Newey-West errors. The p-value that counts is a placebo: the signal rotated against returns by every shift of 20 days or more. Benjamini-Hochberg at 10%. The secondary family is the same at E0.
- **Copy rules, entry E1, 10 bps a side:** R1 sign of the latest flow; R2 sign of the latest residual flow; R3 sign of the 5-day flow sum; R4 after a day with a flow above 1 standard deviation in size, hold its direction 5 days. Long/short primary, long/flat secondary. Placebo by rotating the positions.
- **Splits:** cash-creation regime (to 28 Jul 2025) and in-kind regime; calendar years; without the transcribed days.
- **Grade rule:** "supported" needs a primary test surviving false-discovery control in the copy direction, and a primary rule with a Sharpe of 1 or more after costs and placebo p below 0.05, positive in both regimes.
- **Known before the tests were written:** the published summaries of section 2, and that Bitcoin fell from about 77,000 to about 59,000 USD in November 2026 during a run of outflows.

The placebo was checked on this sample: with a simulated signal as persistent as the flow and no link to returns it rejects 4.3% of the time at a nominal 5%; it finds a planted effect of the estimated size 49% of the time.

### 4.1 Replication of the published numbers

| | Published | Here |
|---|---|---|
| Same-day correlation | 0.41 (DWF), Spearman 0.427 (note) | 0.416, Spearman 0.430 |
| Previous-day correlation | Spearman 0.417 (note) | 0.401, Spearman 0.413 |
| Next-day correlation | 0.09 (DWF), Spearman 0.073 (note) | 0.091, Spearman 0.072 |
| Flow explained by price and past flows, out of sample | 46.5% (note) | 47.0% |
| Flow per 1% return the day before | +45 million USD (note) | +50 million USD |

A different price source and 31 more days give the same picture, so the clocks are aligned as in the published work.

## 5. Results

### 5.1 Correlation of day t's flow with the return of day t+k (16:00 to 16:00 ET)

| k | -5 | -4 | -3 | -2 | -1 | 0 | +1 | +2 | +3 | +4 | +5 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Pearson | 0.06 | 0.12 | 0.12 | 0.15 | 0.40 | 0.42 | 0.09 | 0.01 | -0.01 | 0.02 | 0.01 |

By year, same day / previous day / next day: 2024 0.36 / 0.44 / 0.09; 2025 0.35 / 0.44 / 0.05; 2026 0.59 / 0.33 / 0.13.

The same-day number has no direction: buying through the funds can move the price, and a rising price brings buyers. *Corrected:* the previous-day number is not clean evidence of "price first, flow second" either. Most of it comes from IBIT, whose number is dated a day after the activity (section 12.3). For the other funds the previous-day correlation is 0.22 and the same-day one 0.48.

### 5.2 Pre-registered regressions, entry E1 (forward return per standard deviation of signal)

| Signal | Days ahead | Slope | t | Placebo p | q | t cash / in-kind | t 2024 / 2025 / 2026 |
|---|---|---|---|---|---|---|---|
| flow_z | 1 | +0.20% | 2.38 | 0.012 | **0.072** | 0.82 / 2.10 | 0.79 / 0.51 / 2.29 |
| flow_z | 5 | +0.46% | 1.31 | 0.203 | 0.26 | 0.26 / 0.88 | 0.10 / -0.13 / 1.61 |
| flow_z | 10 | +1.30% | 2.01 | 0.055 | 0.13 | 1.51 / 0.87 | 1.53 / -0.15 / 2.32 |
| flow_sign | 1 | +0.22% | 2.09 | 0.038 | 0.13 | 1.31 / 1.18 | 1.30 / 0.80 / 1.07 |
| flow_sign | 5 | +0.27% | 0.75 | 0.455 | 0.46 | -0.27 / 0.69 | -0.97 / 0.07 / 1.44 |
| flow_sign | 10 | +0.74% | 1.17 | 0.148 | 0.25 | 0.20 / 0.90 | -0.06 / -0.25 / 1.84 |
| resid_z | 1 | +0.34% | 2.70 | 0.007 | **0.072** | 1.49 / 2.08 | 1.35 / 0.34 / 2.49 |
| resid_z | 5 | +0.31% | 1.09 | 0.349 | 0.38 | 0.64 / 0.21 | 0.09 / 0.51 / 0.67 |
| resid_z | 10 | +0.72% | 1.44 | 0.220 | 0.26 | 1.06 / 0.39 | 1.20 / -0.27 / 1.66 |
| flow5_z | 1 | +0.12% | 1.29 | 0.202 | 0.26 | 0.06 / 1.04 | -0.10 / -0.05 / 1.69 |
| flow5_z | 5 | +0.70% | 1.64 | 0.108 | 0.22 | 1.14 / 0.66 | 1.08 / -0.71 / 2.13 |
| flow5_z | 10 | +1.59% | 2.14 | 0.052 | 0.13 | 1.23 / 1.36 | 1.08 / 0.24 / 2.50 |

- 3 of 12 with placebo p below 0.05, all in the copy direction; **2 survive false-discovery control**; 12 of 12 slopes positive.
- Without the 31 transcribed days the two survivors have t 1.91 and 2.32.
- 2025 is the weak year throughout. 2026 is the strong one.
- At E0 (not tradeable): 4 of 12 nominal, 3 survivors; flow_z at one day +0.29%, t 3.07; resid_z +0.54%, t 3.25.

Power: 702 days detect a daily correlation of 0.106 with 80% probability, worth a Sharpe of about 1.7. An edge worth a Sharpe of 1 would be found only 39% of the time. So the sample is short for this question in both directions.

### 5.3 Copy rules, entry E1, after 10 bps a side, 1,000 USD

| Rule | Sharpe | Return a year | Max drawdown | Trades | Placebo p | At 5 / 20 bps | Cash / in-kind | 2024 / 2025 / 2026 |
|---|---|---|---|---|---|---|---|---|
| R1 sign, long/short | 0.93 | +40% | -398 USD | 220 | 0.021 | 1.11 / 0.57 | 1.19 / 0.60 | 1.54 / 0.29 / 0.83 |
| R2 residual, long/short | 0.82 | +34% | -436 | 309 | 0.016 | 1.13 / 0.19 | 0.67 / 0.94 | 2.35 / -0.56 / 1.24 |
| **R3 5-day sum, long/short** | **1.34** | +58% | -410 | 78 | 0.008 | 1.41 / 1.21 | 1.45 / 1.22 | 1.74 / -0.14 / 2.41 |
| R4 big flow, long/short | 0.82 | +31% | -484 | 101 | 0.077 | 0.89 / 0.69 | 0.44 / 1.34 | 0.36 / 0.28 / 2.00 |
| R1 sign, long/flat | 0.87 | +29% | -357 | 220 | 0.020 | 0.99 / 0.63 | 1.79 / -0.35 | 2.10 / 0.20 / -0.08 |
| R2 residual, long/flat | 0.78 | +22% | -324 | 308 | 0.011 | 1.02 / 0.32 | 1.75 / -0.13 | 3.50 / -0.41 / 0.23 |
| R3 5-day sum, long/flat | 1.09 | +36% | -373 | 78 | 0.006 | 1.13 / 1.01 | 1.77 / 0.08 | 1.97 / -0.11 / 1.07 |
| R4 big flow, long/flat | 1.12 | +33% | -346 | 70 | 0.024 | 1.16 / 1.03 | 1.49 / 0.59 | 1.48 / 0.78 / 1.02 |
| 1,000 USD long, re-set every day (*not* a buy-and-hold) | 0.40 | +17% | -692 | 1 | | | | |

- R3 long/short: 1,604 USD on 1,000 over 698 days; the long side made 1,072 and the short side 687. Without the transcribed days 1.16.
- Best of the four long/short rules by chance: under a common rotation the best one reaches 1.34 in 2.0% of cases (median best 0.23).
- Funding on perpetuals and borrow costs are not in these numbers.
- *Corrected:* every line of this table holds 1,000 USD re-set at each entry and annualises trading-day periods with 252. "Return a year" is profit per year on that constant 1,000 USD, not a compounded return. The last line is the matching benchmark for that bookkeeping; someone who bought 1,000 USD of Bitcoin at the first entry and held made 135 USD (52,212 to 59,250), a Sharpe of 0.07.

**Grade: supported.** Two primary tests survive, and R3 long/short has a Sharpe above 1 after costs, placebo p 0.008, and is positive in both regimes.

### 5.4 What latency costs

Return from the entry time to 16:00 ET of the next trading day, per standard deviation of flow:

| Entry (ET) | 16:00 | 18:00 | 20:00 | 22:00 | 00:00 | 02:00 | 04:00 | 09:30 next day |
|---|---|---|---|---|---|---|---|---|
| flow_z slope | 0.29% | 0.34% | 0.29% | 0.26% | 0.23% | 0.24% | 0.20% | 0.16% |
| t | 3.1 | 3.8 | 3.4 | 3.2 | 2.9 | 3.0 | 2.6 | 2.2 |

- About 45% of the next-day effect is gone by 09:30 the next morning. An entry when the table completes, around midnight to 02:00 ET, would keep about 80%.
- *Withdrawn:* the first version said the drift after E1 comes from "E1 to the next 16:00 ET (+0.16%, t 2.2)" and read that as the next session's flow moving the price. That window contains the whole weekend after a Friday flow. Split properly (section 12.2), the next US session itself contributes +1 bp (t 0.1); the drift is in the wait while US markets are shut (+61 bps, t 2.4, 157 waits) and, weakly, overnight.
- *Corrected:* "an entry when the table completes keeps about 80%" applies to ordinary days only. There the drift from a 02:00 ET entry to the next morning is +20 bps (t 1.7) against +8 bps from 09:30. After Friday flows the hours before the entry are worth 4 bps.
- Rules at E0 against E1 (long/short Sharpe): R1 1.07 against 0.93, R2 1.20 against 0.82, R3 1.05 against 1.34, R4 0.83 against 0.82. Knowing the exact flow at the close would add at most 0.1 to 0.4 to the daily rules and nothing to the slow ones.

## 6. Diagnostics (post hoc; they explain, they add no test)

**Flow rules against price-momentum rules, same grid and costs:**

| Window (days) | 1 | 2 | 3 | 5 | 7 | 10 | 15 | 20 |
|---|---|---|---|---|---|---|---|---|
| Sign of flow sum, Sharpe | 0.85 | 0.06 | 0.51 | **1.34** | 0.68 | 0.76 | 0.91 | 1.27 |
| Sign of price return, Sharpe | -0.14 | 0.39 | -0.15 | 0.56 | -0.30 | 0.45 | 0.17 | 0.41 |

- Every flow window is positive; median 0.81. As a family they beat random timing (a median that high in 1.1% of rotations). The 5-day window chosen in advance happens to be the best of its neighbours.
- With the day's return and the 5-day return as controls, flow_z keeps a slope of +0.21% (t 1.92) and resid_z +0.34% (t 2.44). Price returns alone predict nothing (t 0.1 and 1.1).
- R3 on days when flow and price trends agree: Sharpe 1.35. When they disagree: 1.34.

**Concentration of R3:**
- By quarter (USD on 1,000): 2024 +115, +204, +11, +456; 2025 -67, +158, -75, -67; 2026 +158, +314, +176, +220.
- Best 5 days 547 USD, best 10 days 948 of 1,604. Sharpe without the best 5 / 10 / 20 days: 0.94 / 0.61 / -0.01.
- 78 holding spells, 47% winners, median 6 days; the best 5 spells made 1,285 USD.
- Leaving out any one quarter: Sharpe between 1.08 and 1.54.
- Block bootstrap, 90% interval for the Sharpe: 0.42 to 2.28; below 1 in 28% of draws.

**One trading day late:** R1 0.85 to -0.54, R2 0.82 to -0.83, R3 1.34 to 0.47 (placebo p 0.15). *Corrected:* the first version concluded "the whole effect is the first day". For R3 that is wrong: the first period after each change of position made 343 USD of the 1,604 and the other 620 periods made 1,261 (Sharpe 1.20 on their own). A full trading day of delay costs about 1,000 USD because a long/short rule is on the wrong side on those 78 days, and because Friday's flow is then used only from Tuesday, after the weekend. Delays of hours do not matter for R3 (section 12.2).

**After the published samples:** from May 2025 on (after Lim's sample): flow_z +0.20%, t 2.11, 396 days; R3 Sharpe 1.27. The 30 days after the residual-flow note's snapshot: Bitcoin -27.7%, R3 +268 USD, R1 +98; too few days to mean anything alone.

**Inflow against outflow days:** from E1 to the next entry (24 hours, or 72 to 96 after a Friday or pre-holiday flow) +0.19% after inflows (422 days), -0.19% after outflows (300). After flows above +1 standard deviation: +0.43% next day, +1.18% over five days (153 days). Below -1: -0.33% and -0.62% (71 days).

**Which funds:** sign of IBIT's flow alone 0.18, of the other funds 0.77; 5-day sums 0.98 and 0.47. No stable pattern.

## 7. The intraday ("front-run the number") version

The condition set in advance is met: the not-tradeable E0 family has three survivors, so knowing the flow earlier is worth something. Not tested yet, and three things are already clear:

- **Forecasting the flow from price is worthless.** The part of the flow that price predicts is price momentum, and momentum rules earn nothing here. The predictive part is the surprise, which price cannot give.
- **The ceiling is modest.** A perfect estimate at the close adds at most 0.1 to 0.4 of Sharpe to the daily rules (section 5.4). A real estimate would be noisy and add less.
- **The cheap gain is speed after publication, not before.** Trading when the table completes instead of at 09:30 keeps about 80% of the effect instead of 55%. This needs a record of when each fund's number appears, which does not exist for the past. *Corrected:* this gain exists on ordinary days only, and there it is not established (+20 bps from 02:00 ET against +8 from 09:30, t 1.7; section 12.2).

A true intraday estimate needs ETF volume and premium data during the session, which this environment cannot reach.

## 8. Checks

- Recomputed with pandas and statsmodels straight from the raw CSV files, sharing no code with the pipeline: three correlations, two regressions (slope, t, n), rules R1 and R3 and buy-and-hold (Sharpe, return, PnL, drawdown, trades). All match to four decimals (`results/independent_check.txt`).
- Order of work in the local git history: `b4ef30b` flow audit and pre-registration; `b6c9d00` prices, panel, signals; `3b931ad` first run of tests and rules; `1f9838a` diagnostics and checks.
- No change was made to the pre-registered tests or rules after the first run.
- Sections 5.4 (the split by time of day), 6 and 7 are post hoc.

## 9. Could not be verified

- That the complete table was public by 09:30 ET on every day since 2024. Timed exactly on five days in Sep and Oct 2026 (IBIT posted 23:45 to 02:12 ET) and bounded on one more (27 Nov 2026). Nothing for 2024 and 2025. If IBIT's number were always a day stale the rules would read 0.66 (R1) and 0.98 (R3) instead of 0.85 and 1.34 (section 12.2).
- Same-night provisional values. A fund shown as 0.0 in the evening can be filled in later; the backtest uses final values.
- The 7 transcribed days without a second source (15 to 23 Oct 2026), beyond row sums.
- Per-fund revisions (only totals could be compared across vintages).
- Prices from one venue (Bitstamp); fills at a minute close, no spread model beyond the 10 bps.
- Funding and borrow. *Estimated on 29 Nov 2026 from Binance's BTCUSDT perpetual funding history (public copy on GitHub, to 31 Oct 2026):* the 5-day rule would have paid 86 USD net on 1,000 over 2.7 years (32 a year: 134 paid while long, 48 received while short) and the sign rule 58 (21 a year), against backtest profits of 1,586 and 998. Other venues differ; not modelled in the paper book.
- Farside's terms for automated reading.

## 10. Next step

Revised after the review.

1. **Paper trade it, as `monitor`, with honest expectations.** *Started on 29 Nov 2026, section 13.* R3 (sign of the 5-day flow sum, long/short, 09:30 ET) and R1 (sign of the day's flow), both fixed by this document. The published rows are per UTC day and carry no "ordinary" or "weekend/holiday" tag; the split has to be computed from the dates. At the effect measured here the long periods need about 104 observations, close to two years, to reach t 2 on new data; at half the effect, more than seven years. A paper trade will not settle this quickly. The job logs when each session total first appears at its source; per-fund times are not available from that source.
2. **Ether ETFs (from July 2024) as the fast second sample.** *Run on 29 Nov 2026: same sign, not significant, section 13.2.* The same split, fixed in advance: does Friday's Ether ETF flow sign predict Ether's weekend? About 120 weekends already exist. Ether's weekends move with Bitcoin's, so it is a partial check, not an independent one.
3. **Ordinary days at publication time.** With the log from step 1, test entering when IBIT's number lands (around 00:00 to 02:00 ET) instead of 09:30. The backtest hints at +20 bps a day against 6 bps of costs, t 1.7: not established.
4. **Intraday estimate** only if a source of intraday ETF volume and premium is available.
5. **Not proposed:** a weekend-only rule. It would have shown a Sharpe of 1.03 here, but it was found by looking, on 157 periods, and its weekend leg was strong only in 2024.

## 11. Files (in the study folder)

- `PREREG.md`, `REPORT.md` (this document); `scripts/a1` (flow audit), `b1` (prices and panel), `b2` (signals), `b3` (tests), `b4` (rules), `c1` (diagnostics), `c2` (independent check), `c3` (placebo checks), `stats.py`.
- Review: `scripts/r1_code_audit.py`, `r2_stress.py`, `r3_weekend.py`; `results/review_code_audit.txt`, `review_stress.txt`, `review_weekend.txt`, `review_entry_shift.csv`, `review_r3_utc_daily_pnl.csv`; `data_in/spotcheck_republisher.csv`; `logs/r4_extra.txt`.
- `results/leadlag_corr.csv`, `tests.csv`, `tests_summary.txt`, `latency_ladder.csv`, `rules.csv`, `rules_summary.txt`, `rule_curves.parquet`, `diag_window_and_momentum.csv`, `diagnostics.txt`, `independent_check.txt`, `placebo_checks.txt`.
- `data_in/transcribed_2026-10-15_to_2026-11-27.csv`, `data/flows.parquet`, `panel.parquet`, `signals.parquet`; `logs/`.

## 12. Review: is the logic correct? (29 Nov 2026)

Asked for by the owner after the first version. Done by the same session that ran the study, so it is a self-review, not an independent one. Everything in this section is post hoc. Local commit `adf52b4`.

**Answer: the computation is correct; several conclusions drawn from it were not.** Sections 1 to 10 are corrected in place and marked.

### 12.1 What was checked and held

| Check | Result |
|---|---|
| Clocks | All 723 cut-off and entry stamps equal an independent recomputation, through both daylight-saving changes. The entry is always 17.5 hours after the cut-off and always before the next session's cut-off. |
| Look-ahead | Every flow and every price after day T was scrambled, the signals rebuilt, and days up to T compared, for five values of T. Largest change in any signal: 0. |
| PnL engine | Matches hand-computed cases. Perfect foresight on the same grid gives a Sharpe of 15.9; 2,000 coin-flip position series average -0.56 after costs (95th percentile 0.42). |
| Event-by-event rebuild | A separate simulation on minute prices, with a fixed Bitcoin quantity per holding spell and explicit fills, gives 1,586 USD for R3 (report: 1,604) and 1,099 for R1 (1,119). |
| Flow data | 975 cells on 75 days against a second source: no difference. |
| Publication time | IBIT's number was posted 23:45 to 02:12 New York time on the five days that could be timed exactly, 7 to 10 hours before the 09:30 entry. |
| Price momentum | With the return measured up to the entry price itself, sign-of-return rules over 1, 5, 10 and 20 periods give -0.08, 0.14, 0.28 and 0.50. The flow rules are not momentum in disguise. |
| Second placebo | Positions cut into 20-day blocks and shuffled: p 0.029 for R1 and 0.005 for R3, in line with the rotation placebo. |
| Outliers in the test | With returns winsorised at 1% and 99% the surviving one-day test keeps t 2.30 (2.38 before). Its rank correlation is 0.060 (p 0.11). |

### 12.2 What was wrong: it is a weekend effect

The first version described a drift over "the next 24 hours". The holding period after a flow day is 24 hours for Monday to Thursday flows and 72 hours after a Friday (96 with a holiday). 157 of 702 periods contain a weekend or a holiday.

**The surviving test, split by kind of period** (return from one entry to the next):

| | Periods | Slope per sd of flow | In the flow's direction | Median | Right direction |
|---|---|---|---|---|---|
| Ordinary 24-hour | 545 | +0.10% (t 1.09) | +7.8 bps (t 0.76) | +0.3 bps | 50.1% |
| With a weekend or holiday | 157 | +0.65% (t 2.64) | +69.5 bps (t 2.46) | +49.2 bps | 57.3% |

Per 24 hours that is 7.8 bps against 22.9 bps. The difference between the two kinds has t 2.05. The other surviving test, on the residual flow, is less one-sided: +0.26% (t 2.17) on ordinary periods and +0.65% (t 1.92) on long ones.

**The rules, split the same way** (net, USD on 1,000):

| | Ordinary (542 periods) | Weekend or holiday (156 periods) |
|---|---|---|
| R1 sign | +42 (2024 +85, 2025 +8, 2026 -51) | +977 (+522, +100, +354) |
| R3 5-day sum | +331 (+244, -335, +422) | +1,272 (+541, +284, +447) |

On ordinary days R1 earns 389 USD before costs and pays 347 in costs.

**Where inside the period the drift is earned** (in the flow's direction, bps):

| Leg | All days | Ordinary | Weekend or holiday |
|---|---|---|---|
| Cut-off to the 09:30 entry (not tradeable at E1) | +12.0 (t 1.8) | +14.4 (t 1.7) | +4.0 (t 0.5) |
| Entry to 09:30 of the next session (the wait while US markets are shut) | +13.6 (t 2.4) | none | +60.9 (t 2.4) |
| Next US session, 09:30 to 16:00 | +1.0 (t 0.1) | -0.7 (t -0.1) | +6.7 (t 0.4) |
| Night after, 16:00 to the next entry | +7.1 (t 1.1) | +8.5 (t 1.1) | +1.9 (t 0.1) |

- The next US session, where the first version placed the effect, contributes nothing.
- The wait itself, 157 observations: median +37 bps, right direction 54.8%. By year: 2024 +146 bps (t 2.8), 2025 +28 (t 0.7), 2026 +8 (t 0.2). In 2026 the long periods still paid (+354 USD for R1), but through the Monday that follows, not through the weekend itself.
- Five weekends make 5,264 of the 9,558 bps: 2 Aug 2024 (flow -237, weekend -21.8%), 28 Feb 2025 (+94, +9.8%), 4 Apr 2025 (-65, -7.5%), 8 Nov 2024 (+293, +6.9%), 12 Jul 2024 (+310, +6.7%). Without the five best the mean is +28 bps (t 1.5); without the five best and the five worst, +49 bps (t 2.8).
- It follows the flow, not the price: the weekend moved +8 bps in the direction of Friday's return (t 0.3), +22 bps in the direction of the week's return (t 0.9), +61 bps in the direction of Friday's flow (t 2.4). Shuffling the flow signs among the 157 waits gives p 0.010.
- On ordinary days an earlier entry would have caught more: +19 to +20 bps from 00:00 or 02:00 ET to the next morning (t 1.6 to 1.7) against +8 bps from 09:30. A sign-following rule pays about 6 bps a day in costs. Not established.

**Entry time for the rules** (the whole clock moved; E1 is 09:30):

| Entry (ET) | 20:00* | 00:00* | 02:00 | 04:00 | 09:30 | 11:00 | 12:30 | 14:00 | 16:00 |
|---|---|---|---|---|---|---|---|---|---|
| R1 Sharpe | 1.31 | 1.10 | 1.17 | 1.17 | 0.85 | 0.81 | 0.80 | 0.69 | 0.27 |
| R3 Sharpe | 1.30 | 1.22 | 1.36 | 1.37 | 1.34 | 1.52 | 1.46 | 1.28 | 1.11 |

\* before IBIT's number was posted on the days that could be timed. R3 does not depend on the hour. R1 gains about 0.3 from trading at publication.

**If IBIT's number were missing at the entry:** with IBIT one day stale, R1 0.66 (p 0.041) and R3 0.98 (p 0.035); with the other funds only, 0.77 and 0.47.

**R3, first period after a change of position against the rest:** 78 first periods made 343 USD net (498 before costs); the other 620 made 1,261, with a Sharpe of 1.20 on their own.

### 12.3 What was wrong: the dating of IBIT's number

| Correlation of the fund's flow with the return of | the day before | the same day |
|---|---|---|
| IBIT, whole sample | 0.39 | 0.18 |
| IBIT, 2024 | 0.41 | 0.08 |
| IBIT, 2025 to 28 Jul (cash creations) | 0.41 | 0.02 |
| IBIT, from 29 Jul 2025 (in-kind allowed) | 0.38 | 0.33 |
| Other funds, whole sample | 0.22 | 0.48 |
| Total as published | 0.40 | 0.42 |
| Total with IBIT's number moved back one day | 0.26 | 0.51 |

- Until July 2025 IBIT's number had no link with the same day's return and a strong one with the day before, while the other funds as a group are the reverse (FBTC 0.23 and 0.42, BITB 0.07 and 0.44, ARKB 0.19 and 0.34; GBTC shows little link either way). The other funds' flow correlates 0.22 with IBIT's number of the same date and 0.47 with IBIT's number dated a day later. IBIT's figure describes the previous day's activity. (Why: not checked. A count of shares that settles a day after the order would do it.)
- So in the published table the "day before" correlation of 0.40 is mostly this lag. With IBIT re-dated, flows move with the same day's price (0.51) and half as much with the day before (0.26). The day-to-day persistence of the total falls from 0.54 to 0.45.
- No look-ahead follows from this: the rules use each number when it is published. It means the table is older information than it looks.

### 12.4 What was wrong: bookkeeping and labels

| Same trades | R3 | R1 | Always long |
|---|---|---|---|
| Report: 1,000 USD re-set at each entry, trading-day periods, x sqrt(252) | 1.34 | 0.93 | 0.40 |
| 1,000 USD re-set at each mark, booked per UTC day, x sqrt(365) | 1.23 | 0.78 | 0.32 |
| Fixed Bitcoin quantity per spell, booked per UTC day, x sqrt(365) (what a paper book and the dashboard would show) | 1.20 | 0.83 | 0.07 |

- Profits are the same to within 2%; the per-day booking shows about 8% more volatility.
- The "always long" line earns about 400 USD when re-set daily (385 to 416 from the first R3 entry, depending on when it is re-set), because it sells into rises and buys into falls every day. Bought once and held, 1,000 USD made 135 USD.

### 12.5 What the review does to the conclusions

- **Grade:** unchanged, "supported". The rule was fixed in advance, its inputs were right, and R3 stays above 1 under the dashboard's definition (1.20).
- **What the result is:** not "copy the flow every day". On ordinary days the copy rule has no demonstrated edge after costs at a next-morning entry. The result is "the periods that span a weekend or holiday move in the direction of the last flow", on 157 periods, with the weekend leg itself strong only in 2024.
- **Why that deserves less trust than the headline p-values:** the split was found by looking; weekend returns are fat-tailed and five news weekends carry half of the leg; no mechanism is established (the funds do not trade at weekends, and the one mechanism proposed here was wrong).
- **Why it is not nothing:** the long periods paid in each of the three years for both rules; the weekend follows the flow and not the price; trimming both tails strengthens it.
- **What it takes to know:** about 104 more long periods (two years) at the measured effect. The Ether sample was run afterwards and did not settle it (section 13.2).
- **Not done:** an independent reviewer; publication times for 2024 and 2025. Funding costs were estimated afterwards (section 9).

## 13. Paper trading and the Ether test (29 Nov 2026)

### 13.1 Paper trading

- **Repository:** https://github.com/Jefersolitario/butcoin_etf_flow. Three modules, about 270 lines: `book.py` (rules, entry clock, PnL of a book), `sources.py` (flow table, Bitcoin price), `run.py` (the job). Four tests, passing on GitHub.
- **Strategies:** `etf_flow_5d` (R3, sign of the 5-day flow sum) and `etf_flow_1d` (R1, sign of the last session), 1,000 USD long/short, 10 bps a fill, both `monitor`.
- **Decision:** once per session, by the first run at or after 09:30 New York time on the next calendar day, with the flow table as that run saw it and at the Bitcoin price of that minute. A late run fills late; nothing is back-dated.
- **Book:** a fixed Bitcoin quantity per holding spell, PnL per UTC day, the bookkeeping of section 12.4. The repository's engine reproduces the review's event-by-event rebuild to 1e-12 on 1,016 days.
- **Backtest as published** (16 Feb 2024 to 28 Nov 2026): `etf_flow_5d` +1,586 USD, Sharpe 1.20, 155 fills; `etf_flow_1d` +998 USD, Sharpe 0.76, 439 fills. The dashboard's own loader reads the files without error and computes the same figures.
- **Paper book:** starts flat on 30 Nov 2026 and opens at its first run with the standing signal (short: the last five sessions total about -2,312 million USD).
- **Job:** five runs a day (13:40, 14:40, 17:40, 21:40 and 00:25 UTC). It logs every new or revised session total with the time it was seen, and refuses to publish if a published day would change.

Differences from the backtest, and what is not verified:
- **The live flow source is not Farside.** Farside refuses automated reads, and working around that was not done. The job reads the open JSON of The Commoner Bitcoin ETF Tracker by TFTC (CC BY 4.0), which takes its recent days from SoSoValue and refreshes at 02:00 and 10:00 UTC. On the five latest sessions it differs from Farside by at most 0.2 million USD. Signs can differ on days close to zero.
- **Publication times are logged at that source's two refreshes a day**, not per fund. The per-fund timing that section 10 asked for cannot be logged from it.
- **The live fetches have not run yet.** The job could not be started by hand from the session (GitHub refused the dispatch). The flow fetch is first exercised by the next scheduled run, the price fetch and the first paper decision by the 00:25 UTC run on 30 Nov. The tests cover the logic, not the two outside endpoints.
- **Dashboard:** pull request https://github.com/Jefersolitario/portfolio-trading-strategies/pull/5 adds the source. The dashboard's loader reads it over HTTPS without error and its 16 tests pass. Not merged.

### 13.2 The Ether test (run 29 Nov 2026)

**Grade by the rule fixed in advance: same sign, not significant.** The Ether ETF flow says nothing detectable about Ether, so the second sample gives the Bitcoin finding no independent support.

- **Plan:** `research/eth/PREREG_ETH.md` on the `research` branch, written before any Ether data was read and amended, also before, for the inputs that could be reached: Coinbase hourly candles, so the entry is 10:00 New York time.
- **Data:** 591 flow days, 23 Jul 2024 to 27 Nov 2026, totals read from the 29 monthly pages of the site that republishes Farside. Every month matches the page's own summary on six figures: net flow, number of days, inflow days, outflow days, and the largest inflow and outflow with their dates. The flows were committed before any price was joined.
- **The one test that counts:** on the 126 long periods Ether moved +30.9 bps in the direction of the Ether flow sign (t 0.70, median -4.1 bps, right direction 50.0%). Sign-shuffle p 0.24.

Reported without a grade:

| | Result |
|---|---|
| Ordinary periods (451) | +2.4 bps (t 0.15) |
| The wait alone, long periods | -44.9 bps (t -1.08): the opposite sign to Bitcoin's +61 |
| By year, long periods | 2024 +13 bps (25), 2025 +26 (55), 2026 +46 (46); no t above 0.8 |
| Rules on Ether, 10 bps a side | R1 Sharpe 0.08, R3 0.23; rotation p 0.30 and 0.31. Long periods +302 and +705 USD, ordinary -186 and -385 |
| Ether and Bitcoin long-period returns | correlation 0.81; the two flow signs agree on 74.6% of long periods |
| Ether minus Bitcoin, in the direction of the Ether flow | +5.9 bps (t 0.22) |
| Flow signs differ (32 periods): Ether in the direction of its own flow | -147 bps (t -1.78): it went with Bitcoin's flow |
| Flow signs agree (94 periods) | +91 bps (t 1.80) |
| Ether in the direction of the Bitcoin flow | +105 bps (t 2.45, right direction 59.5%) |
| Bitcoin in the direction of the Bitcoin flow, this window and clock | +71 bps (t 2.52): the Bitcoin study's own days, not new evidence |
| Bitcoin in the direction of the Ether flow | +25 bps (t 0.86) |

What it means:
- **No confirmation.** A flow that predicted its own asset's weekends would have shown here. It did not: the mean is small, the median is negative and the direction is right half the time.
- **No rejection either.** The 95% interval for the Ether mean is about -56 to +118 bps, which holds both zero and the Bitcoin effect. This low power was stated before the test.
- **Only the Bitcoin flow lines up with either coin.** Ether following the Bitcoin flow is the Bitcoin result seen through an asset that moves 0.81 with it. It is not a second sample.
- **It weakens one mechanism.** If ETF buying pushing the fund's own asset were the story, Ether flows should work on Ether. What is left is "the Bitcoin flow sign as a signal for the whole market over long periods", or chance.
- **The practical conclusion is unchanged:** paper trade as `monitor` and wait. There is no other independent sample to reach for.
