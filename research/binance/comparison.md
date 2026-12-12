# Bitstamp against Binance prices

## Backtest, after 10 bps a fill, on 1,000 USD

| strategy | prices | days | pnl_usd | sharpe | sortino | max_drawdown_usd | fills |
| --- | --- | --- | --- | --- | --- | --- | --- |
| etf_flow_5d | Bitstamp, as published | 1018 | 1578.05 | 1.2 | 1.86 | 443.56 | 155 |
| etf_flow_5d_binance | Binance BTCUSDT | 1018 | 1581.39 | 1.21 | 1.88 | 441.47 | 155 |
| etf_flow_1d | Bitstamp, as published | 1018 | 987.88 | 0.75 | 1.11 | 460.78 | 439 |
| etf_flow_1d_binance | Binance BTCUSDT | 1018 | 1003.59 | 0.77 | 1.14 | 460.33 | 439 |

## Paper, after 10 bps a fill, on 1,000 USD

| strategy | prices | days | pnl_usd | sharpe | sortino | max_drawdown_usd | fills |
| --- | --- | --- | --- | --- | --- | --- | --- |
| etf_flow_5d | Bitstamp, as published | 12 | 235.12 | 6.79 | 16.32 | 124.52 | 3 |
| etf_flow_5d_binance | Binance BTCUSDT | 12 | 235.47 | 6.83 | 16.53 | 123.51 | 3 |
| etf_flow_1d | Bitstamp, as published | 12 | -129.63 | -5.87 | -6.69 | 191.14 | 9 |
| etf_flow_1d_binance | Binance BTCUSDT | 12 | -127.59 | -5.8 | -6.66 | 190.32 | 9 |

## Binance against the stored price at the decision minutes (bps, positive: Binance higher)

| n | median_abs_bps | p99_abs_bps | median_signed_bps |
| --- | --- | --- | --- |
| 708 | 3.9 | 17.75 | 1.39 |

| decided_utc | stored_usd | binance_usdt | bps |
| --- | --- | --- | --- |
| 2024-03-09 14:30:00 | 68464.0 | 68299.96 | -24.0 |
| 2025-01-01 14:30:00 | 93719.0 | 93919.99 | 21.4 |
| 2026-12-04 21:36:00 | 48167.23 | 48268.01 | 20.9 |
| 2026-10-31 13:30:00 | 77330.65 | 77490.85 | 20.7 |
| 2026-02-05 14:30:00 | 69988.0 | 70129.13 | 20.2 |

## Binance against the stored price at the daily marks (bps, positive: Binance higher)

| n | median_abs_bps | p99_abs_bps | median_signed_bps |
| --- | --- | --- | --- |
| 1030 | 4.12 | 20.22 | 1.17 |

| date | stored_usd | binance_usdt | bps |
| --- | --- | --- | --- |
| 2026-10-29 | 77792.67 | 77991.89 | 25.6 |
| 2024-03-08 | 68285.0 | 68124.19 | -23.5 |
| 2026-10-30 | 77187.27 | 77368.77 | 23.5 |
| 2026-11-20 | 58813.83 | 58951.51 | 23.4 |
| 2026-11-21 | 60078.34 | 60215.77 | 22.9 |
