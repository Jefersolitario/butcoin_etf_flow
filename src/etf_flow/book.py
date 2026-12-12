"""The rules and the paper book: decisions in, daily PnL out. Pure functions, no network and no files."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from zoneinfo import ZoneInfo

import polars as pl

NEW_YORK = ZoneInfo("America/New_York")
TICKET_USD: float = 1_000.0     # size of every position
COST_PER_SIDE: float = 0.001    # 10 bps charged on every fill


@dataclass(frozen=True)
class Rule:
    """A strategy: hold `TICKET_USD` of Bitcoin, long or short, on the side of the sign of `signal`."""

    id: str
    name: str
    signal: str         # column of the decisions table
    role: str           # "portfolio": counted in the dashboard's portfolio totals; "monitor": shown for comparison only
    description: str


RULES: tuple[Rule, ...] = (
    Rule("etf_flow_5d_binance", "ETF flow, 5-day sum", "flow_5d_usd_m", "portfolio",   # promoted by the owner on 12 Dec 2026
         "Long 1,000 USD of BTC while the net flow of the US spot Bitcoin ETFs over the last five sessions is positive, "
         "short while it is negative. Decided once per session, from 09:30 New York time on the next calendar day."),
    Rule("etf_flow_1d_binance", "ETF flow, last session", "flow_usd_m", "monitor",
         "Long 1,000 USD of BTC after a session of net inflow into the US spot Bitcoin ETFs, short after a session of "
         "net outflow. Decided once per session, from 09:30 New York time on the next calendar day."),
)


def entry_time(flow_date: dt.date) -> dt.datetime:
    """Earliest time (naive UTC) a session's flow may be traded: 09:30 New York time on the next calendar day."""
    local = dt.datetime.combine(flow_date + dt.timedelta(days=1), dt.time(9, 30), tzinfo=NEW_YORK)
    return local.astimezone(dt.timezone.utc).replace(tzinfo=None)


def next_entry(now: dt.datetime) -> dt.datetime:
    """The first entry time (naive UTC) after `now`: 09:30 New York time, Tuesday to Saturday, after a weekday session."""
    session: dt.date = now.date() - dt.timedelta(days=2)
    while session.weekday() > 4 or entry_time(session) <= now:
        session += dt.timedelta(days=1)
    return entry_time(session)


def daily_pnl(decisions: pl.DataFrame, marks: pl.DataFrame, signal: str) -> pl.DataFrame:
    """PnL per UTC day of holding `TICKET_USD` of Bitcoin on the side of the sign of `signal`.

    decisions: decided_utc (naive UTC), btc_usd (the fill price) and the `signal` column.
    marks:     date, btc_usd (the price at the end of that UTC day).

    A fill happens only when the side changes: the old position is closed and a new one of `TICKET_USD`
    is opened at the same price, and each of the two pays `COST_PER_SIDE`.

    Returns date, pnl, capital (value of the open position), n_trades (fills that day).
    """
    side = pl.col(signal).sign()
    fills = (
        decisions.sort("decided_utc")
        .filter(side != side.shift(1, fill_value=0.0))                       # keep the decisions that change the side
        .select(
            filled_utc=pl.col("decided_utc"),
            side=side,
            entry_usd=pl.col("btc_usd"),
            old_side=side.shift(1, fill_value=0.0),
            old_growth=(pl.col("btc_usd") / pl.col("btc_usd").shift(1)).fill_null(1.0),   # close price / its entry price
        )
        .with_columns(
            closed_usd=pl.col("old_side") * (pl.col("old_growth") - 1) * TICKET_USD,
            costs_usd=(pl.col("old_side").abs() * pl.col("old_growth") + pl.col("side").abs()) * TICKET_USD * COST_PER_SIDE,
            n_fills=(pl.col("old_side").abs() + pl.col("side").abs()).cast(pl.Int32),
        )
        .with_columns(realised_usd=(pl.col("closed_usd") - pl.col("costs_usd")).cum_sum())
    )
    fills_per_day = fills.group_by(date=pl.col("filled_utc").dt.date()).agg(n_trades=pl.col("n_fills").sum())
    return (
        marks.sort("date")
        .with_columns(marked_utc=pl.col("date").dt.offset_by("1d").cast(pl.Datetime("us")))   # the end of the day
        .join_asof(fills, left_on="marked_utc", right_on="filled_utc")                        # the position in force
        .drop_nulls("side")
        .with_columns(position_usd=pl.col("side") * TICKET_USD * pl.col("btc_usd") / pl.col("entry_usd"))
        .with_columns(equity_usd=pl.col("realised_usd") + pl.col("position_usd") - pl.col("side") * TICKET_USD)
        .join(fills_per_day, on="date", how="left")
        .select(
            "date",
            pnl=pl.col("equity_usd").diff().fill_null(pl.col("equity_usd")),
            capital=pl.col("position_usd").abs(),
            n_trades=pl.col("n_trades").fill_null(0).cast(pl.Int32),
        )
    )
