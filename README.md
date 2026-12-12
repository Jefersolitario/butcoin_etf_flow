# butcoin_etf_flow

Paper trading of one idea: follow the net flow of the US spot Bitcoin ETFs. **No real orders are sent.**

## The rules

| Strategy | Position (1,000 USD of BTC) |
|---|---|
| `etf_flow_5d` | long while the net flow of the last five sessions is positive, short while it is negative |
| `etf_flow_1d` | long after a session of net inflow, short after a session of net outflow |

- A session's flow is decided on once, by the first run at or after **09:30 New York time on the next calendar day**
  (Saturday for a Friday session), with the flow table as that run saw it and at the Bitcoin price of that minute.
- A fill happens only when the side changes. Each fill costs 10 bps. PnL is booked per UTC day.
- Both are published with role `monitor`: the dashboard shows them and keeps them out of the portfolio totals.

## How much to believe it

Backtest, 16 Feb 2024 to 28 Nov 2026, after costs, Sharpe on daily PnL times the root of 365:

| Strategy | PnL on 1,000 USD | Sharpe | Fills |
|---|---|---|---|
| `etf_flow_5d` | +1,586 USD | 1.20 | 155 |
| `etf_flow_1d` | +998 USD | 0.76 | 439 |

- **It is a weekend effect, not a daily one.** The periods that contain a weekend or a holiday (22% of them) made
  79% of the first rule's profit and nearly all of the second's. On ordinary days the drift is about the size of the costs.
- It rests on 157 such periods, the weekend leg was strong only in 2024, and five news weekends carry half of it.
- Ten days made 59% of the first rule's profit, and 2025 lost money.
- Perpetual funding is not in the numbers. On Binance's history it would have cost the first rule about 32 USD a year.
- A second sample did not confirm it. The same test on the Ether ETFs, fixed in advance, came back with the same sign
  and not significant: +31 bps over 126 such periods (t 0.7). Ether's own flow said nothing about Ether.
- At the measured effect, about two years of paper trading are needed to confirm or reject it.

## How it runs

`.github/workflows/paper.yml` runs `python -m etf_flow.run` when GitHub starts it (about twice a day, hours after the
scheduled times). If the next entry time is at most 11 hours away, the run then waits for it and runs again on time
(`src/etf_flow/wait.py`). Each run:

1. reads the last five sessions' flows and logs every new or revised number with the time it was seen (`data/flow_log.csv`);
2. adds one decision for the newest session that has reached its entry time and is newer than the last one decided
   (`data/decisions.csv`): a session published late is traded at the first run after it appears, even if a newer one is already out;
3. adds the closing price of every finished UTC day (`data/marks.csv`);
4. rewrites `results/` in the format the [portfolio dashboard](https://github.com/Jefersolitario/portfolio-trading-strategies)
   reads, and refuses to if a published day would change.

The paper book started flat on 30 Nov 2026 and opens at its first run with the standing signal. Everything before is the backtest.

## Code

| File | What it holds |
|---|---|
| `src/etf_flow/book.py` | the two rules, the entry clock and the PnL of a book: pure functions |
| `src/etf_flow/sources.py` | the flow table and the Bitcoin price: public endpoints, no keys |
| `src/etf_flow/run.py` | the job: log, decide, mark, publish |
| `src/etf_flow/wait.py` | whether a run waits for the next entry time |

```
pip install -e ".[dev]" && pytest -q
```

## Data

- Flows, live: [The Commoner Bitcoin ETF Tracker by TFTC](https://www.tftc.io/bitcoin-etf-flows), open JSON, CC BY 4.0.
- Flows, backtest: the daily table of Farside Investors, in USD millions.
- Bitcoin price: Bitstamp one-minute candles (Coinbase if Bitstamp does not answer).

To show it on the dashboard, add to its `strategies.toml`:

```toml
[[source]]
name = "butcoin_etf_flow"
root = "https://raw.githubusercontent.com/Jefersolitario/butcoin_etf_flow/main/results"
```
