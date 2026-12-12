"""The scheduled job: log the flow table, decide, mark finished days, publish the results.

    python -m etf_flow.run

Every run is safe to repeat. A decision is made once per session, by the first run at or after its entry
time, with the flow table as that run saw it and at the Bitcoin price of that minute. Nothing already
written is ever changed.

Prices: Binance BTCUSDT from the switch (Dec 2026), Bitstamp before. The stored prices stay as they were; the published
backtest is repriced on Binance from `data/binance_backtest_*.csv`, the paper book carries its Bitstamp days over.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import polars as pl

from etf_flow import book, sources

PAPER_START = dt.date(2026, 11, 30)     # first UTC day of the paper book; everything before is the backtest
ROLE = "monitor"                        # the dashboard shows it and keeps it out of the portfolio totals
DATA, RESULTS = Path("data"), Path("results")
TABLES: dict[str, dict[str, pl.DataType]] = {
    "decisions": {"decided_utc": pl.Datetime("us"), "mode": pl.String, "flow_date": pl.Date,
                  "flow_usd_m": pl.Float64, "flow_5d_usd_m": pl.Float64, "btc_usd": pl.Float64},
    "marks": {"date": pl.Date, "btc_usd": pl.Float64},                       # price at the end of each UTC day
    "flow_log": {"seen_utc": pl.Datetime("us"), "flow_date": pl.Date, "flow_usd_m": pl.Float64},
    "binance_backtest_decisions": {"decided_utc": pl.Datetime("us"), "btc_usd": pl.Float64},   # backtest rows only
    "binance_backtest_marks": {"date": pl.Date, "btc_usd": pl.Float64},
}


def load(table: str) -> pl.DataFrame:
    return pl.read_csv(DATA / f"{table}.csv", schema=TABLES[table])


def log_flows(flow_log: pl.DataFrame, flows: pl.DataFrame, now: dt.datetime) -> pl.DataFrame:
    """Record every (session, value) not seen before: when a number first appears and when it is revised."""
    unseen = flows.join(flow_log, on=["flow_date", "flow_usd_m"], how="anti")
    return pl.concat([flow_log, unseen.select(pl.lit(now).alias("seen_utc"), "flow_date", "flow_usd_m")])


def decide(decisions: pl.DataFrame, flows: pl.DataFrame, flow_log: pl.DataFrame, now: dt.datetime) -> pl.DataFrame:
    """Add one paper decision: the newest session that has reached its entry time and is newer than the last one decided.

    A newer session already in the table but not yet due does not hide an older one that is due (a late publication).
    The table holds five sessions only, so the five-session sum takes older ones from the log (latest value seen).
    """
    last_decided: dt.date = decisions.filter(pl.col("mode") == "paper")["flow_date"].max() or dt.date.min
    logged = flow_log.sort("seen_utc").group_by("flow_date").last().select(flows.columns)
    sessions = pl.concat([flows, logged]).unique("flow_date", keep="first").sort("flow_date")   # the table's values win
    due = [day for day in sessions["flow_date"] if last_decided < day and book.entry_time(day) <= now]
    if now.date() < PAPER_START or not due:
        return decisions
    last_five = sessions.filter(pl.col("flow_date") <= due[-1]).tail(5)
    decision = pl.DataFrame({
        "decided_utc": [now], "mode": ["paper"], "flow_date": [due[-1]],
        "flow_usd_m": [last_five["flow_usd_m"][-1]], "flow_5d_usd_m": [last_five["flow_usd_m"].sum()],
        "btc_usd": [sources.btc_usd(now)],
    }, schema=TABLES["decisions"])
    return pl.concat([decisions, decision])


def mark(marks: pl.DataFrame, now: dt.datetime) -> pl.DataFrame:
    """Add the closing price of every finished UTC day that has none yet."""
    unmarked = pl.date_range(marks["date"].max() + dt.timedelta(days=1), now.date() - dt.timedelta(days=1), eager=True)
    closes = [sources.btc_usd(dt.datetime.combine(day + dt.timedelta(days=1), dt.time())) for day in unmarked]
    return pl.concat([marks, pl.DataFrame({"date": unmarked, "btc_usd": closes}, schema=TABLES["marks"])])


def former_id(rule: book.Rule) -> str:
    """The id the rule was published under while priced on Bitstamp; its results are kept as an archive."""
    return rule.id.removesuffix("_binance")


def on_binance(decisions: pl.DataFrame, marks: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame]:
    """The stored tables with the backtest's prices replaced by Binance's. Paper prices stay as stored."""
    return (decisions.update(load("binance_backtest_decisions"), on="decided_utc"),
            marks.update(load("binance_backtest_marks"), on="date"))


def daily_results(rule: book.Rule, decisions: pl.DataFrame, marks: pl.DataFrame) -> pl.DataFrame:
    """The rule's backtest book and its paper book, one row per UTC day. Each book starts flat."""
    in_paper = pl.col("date") >= PAPER_START
    books = [
        book.daily_pnl(decisions.filter(pl.col("mode") == mode), marks.filter(in_paper if mode == "paper" else ~in_paper), rule.signal)
        .select("date", pl.lit(mode).alias("mode"), "pnl", "capital", "n_trades")
        for mode in ("backtest", "paper")
    ]
    return pl.concat(books)


def keep_history(published: Path, daily: pl.DataFrame) -> None:
    """Refuse to publish if a day already published would disappear or change."""
    if published.exists():
        compared = pl.read_parquet(published).join(daily, on=["date", "mode"], how="left", suffix="_now")
        changed = compared.filter(pl.col("pnl_now").is_null() | ((pl.col("pnl") - pl.col("pnl_now")).abs() > 0.01))
        if changed.height:
            raise RuntimeError(f"{published}: {changed.height} published days would change, first {changed['date'][0]}")


def backtest_stats(rule: book.Rule, daily: pl.DataFrame) -> dict[str, object]:
    """One line of the dashboard's backtest table. Sharpe and Sortino are on daily PnL, times the root of 365."""
    backtest = daily.filter(pl.col("mode") == "backtest")
    pnl, equity = backtest["pnl"], backtest["pnl"].cum_sum()
    downside: float = (pnl.clip(upper_bound=0.0) ** 2).mean() ** 0.5
    return {"strategy_id": rule.id, "name": rule.name, "paper_traded": True, "role": ROLE,
            "start": backtest["date"].min(), "end": backtest["date"].max(), "buys": int(backtest["n_trades"].sum()),
            "pnl": pnl.sum(), "sharpe": pnl.mean() / pnl.std() * 365 ** 0.5, "sortino": pnl.mean() / downside * 365 ** 0.5,
            "max_dd": (equity.cum_max().clip(lower_bound=0.0) - equity).max()}


def publish(decisions: pl.DataFrame, marks: pl.DataFrame, now: dt.datetime) -> None:
    """Write the files the portfolio dashboard reads: index, one manifest and one daily table per rule, a summary."""
    stats: list[dict[str, object]] = []
    decisions, marks = on_binance(decisions, marks)
    for rule in book.RULES:
        daily = daily_results(rule, decisions, marks)
        folder = RESULTS / rule.id
        folder.mkdir(parents=True, exist_ok=True)
        keep_history(folder / "daily.parquet", daily)
        daily.write_parquet(folder / "daily.parquet")
        switched: dt.date = pl.read_parquet(RESULTS / former_id(rule) / "daily.parquet")["date"].max() + dt.timedelta(days=1)
        description = (f"{rule.description} Prices come from Binance (BTCUSDT) from {switched}; earlier paper days were priced "
                       f"on Bitstamp, as published under the former id {former_id(rule)}.")
        manifest = {"id": rule.id, "name": rule.name, "market": "BTCUSDT", "currency": "USD", "days_per_year": 365,
                    "backtest_start": str(daily["date"].min()), "paper_start": str(PAPER_START), "description": description,
                    "role": ROLE, "ticket_usd": book.TICKET_USD, "source_repo": "butcoin_etf_flow"}
        (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        stats.append(backtest_stats(rule, daily))
    pl.DataFrame(stats).write_parquet(RESULTS / "backtest_summary.parquet")
    index = {"contract_version": 1, "source": "butcoin_etf_flow", "strategies": [rule.id for rule in book.RULES],
             "data_through": str(marks["date"].max()), "updated_utc": now.isoformat() + "Z"}
    (RESULTS / "index.json").write_text(json.dumps(index, indent=2) + "\n")


def main() -> None:
    now: dt.datetime = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, second=0, microsecond=0)
    flows = sources.recent_flows()
    flow_log = log_flows(load("flow_log"), flows, now)
    decisions = decide(load("decisions"), flows, flow_log, now)
    marks = mark(load("marks"), now)
    publish(decisions, marks, now)                      # raises before anything is saved if history would change
    for table, rows in (("flow_log", flow_log), ("decisions", decisions), ("marks", marks)):
        rows.write_csv(DATA / f"{table}.csv")
    print(f"{now} UTC: flows through {flows['flow_date'][-1]}, {decisions.height} decisions, marked through {marks['date'].max()}")


if __name__ == "__main__":
    main()
