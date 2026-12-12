"""Old (as published, Bitstamp prices) against new (Binance BTCUSDT prices), with the repository's own book and costs.

    python research/binance/compare.py > research/binance/comparison.md      (from the repository root)

Reads data/ and the CSVs that fetch.py downloaded. The paper rows "on Binance" are a what-if: the published
paper book keeps the prices it was traded at.
"""
from __future__ import annotations

import polars as pl

from etf_flow import book, run

HERE = "research/binance"


def stats(daily: pl.DataFrame) -> dict[str, object]:
    """PnL, Sharpe and Sortino as the dashboard computes them (daily USD PnL, times the root of 365), drawdown, fills."""
    pnl, equity = daily["pnl"], daily["pnl"].cum_sum()
    downside: float = (pnl.clip(upper_bound=0.0) ** 2).mean() ** 0.5
    return {"days": daily.height, "pnl_usd": round(pnl.sum(), 2), "sharpe": round(pnl.mean() / pnl.std() * 365 ** 0.5, 2),
            "sortino": round(pnl.mean() / downside * 365 ** 0.5, 2),
            "max_drawdown_usd": round((equity.cum_max().clip(lower_bound=0.0) - equity).max(), 2), "fills": int(daily["n_trades"].sum())}


def binance_everywhere() -> tuple[pl.DataFrame, pl.DataFrame]:
    """Every stored price, paper included, replaced by the Binance price fetched for the same minute or day."""
    minute = pl.read_csv(f"{HERE}/decision_prices.csv", schema={"decided_utc": pl.Datetime("us"), "btc_usd": pl.Float64}, has_header=False, skip_rows=1)
    daily = pl.read_csv(f"{HERE}/daily_closes.csv", schema={"date": pl.Date, "btc_usd": pl.Float64}, has_header=False, skip_rows=1)
    return run.load("decisions").update(minute, on="decided_utc"), run.load("marks").update(daily, on="date")


def gaps(stored: pl.DataFrame, binance: pl.DataFrame, key: str) -> tuple[dict[str, float], pl.DataFrame]:
    """Binance against the stored price in bps: median and 99th percentile of the absolute gap, and the five largest."""
    both = stored.join(binance, on=key, suffix="_binance").select(
        key, stored_usd="btc_usd", binance_usdt="btc_usd_binance", bps=(pl.col("btc_usd_binance") / pl.col("btc_usd") - 1) * 1e4)
    summary = {"n": both.height, "median_abs_bps": round(both["bps"].abs().median(), 2),
               "p99_abs_bps": round(both["bps"].abs().quantile(0.99), 2), "median_signed_bps": round(both["bps"].median(), 2)}
    return summary, both.sort(pl.col("bps").abs(), descending=True).head(5).with_columns(pl.col("bps").round(1))


def markdown(table: pl.DataFrame) -> str:
    rows = [table.columns, ["---"] * table.width, *[[str(v) for v in row] for row in table.iter_rows()]]
    return "\n".join("| " + " | ".join(row) + " |" for row in rows)


if __name__ == "__main__":
    stored = run.load("decisions"), run.load("marks")
    lines = []
    for mode, priced in (("backtest", run.on_binance(*stored)), ("paper", binance_everywhere())):
        rows = []
        for rule in book.RULES:
            old = pl.read_parquet(f"results/{run.former_id(rule)}/daily.parquet").filter(mode=mode)
            new = run.daily_results(rule, *priced).filter(mode=mode)
            rows += [{"strategy": run.former_id(rule), "prices": "Bitstamp, as published", **stats(old)},
                     {"strategy": rule.id, "prices": "Binance BTCUSDT", **stats(new)}]
        lines += [f"## {mode.capitalize()}, after 10 bps a fill, on 1,000 USD", "", markdown(pl.DataFrame(rows)), ""]
    for title, key, table in (("decision minutes", "decided_utc", 0), ("daily marks", "date", 1)):
        summary, largest = gaps(stored[table], binance_everywhere()[table], key)
        lines += [f"## Binance against the stored price at the {title} (bps, positive: Binance higher)", "",
                  markdown(pl.DataFrame([summary])), "", markdown(largest), ""]
    print("# Bitstamp against Binance prices\n\n" + "\n".join(lines).rstrip())
