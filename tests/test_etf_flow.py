"""The book and the job's decision logic, against hand-computed cases and the published history."""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import polars as pl
import pytest

from etf_flow import book, run, sources

REPO = Path(__file__).parents[1]


def test_entry_time_follows_the_new_york_clock() -> None:
    assert book.entry_time(dt.date(2024, 3, 8)) == dt.datetime(2024, 3, 9, 14, 30)     # Friday, winter time
    assert book.entry_time(dt.date(2024, 3, 11)) == dt.datetime(2024, 3, 12, 13, 30)   # Monday, summer time


def test_daily_pnl_by_hand() -> None:
    decisions = pl.DataFrame({"decided_utc": [dt.datetime(2024, 1, 1, 12), dt.datetime(2024, 1, 3, 12)],
                              "btc_usd": [100.0, 121.0], "flow_usd_m": [5.0, -2.0]})
    marks = pl.DataFrame({"date": [dt.date(2024, 1, 1), dt.date(2024, 1, 2), dt.date(2024, 1, 3)], "btc_usd": [110.0, 99.0, 108.9]})
    daily = book.daily_pnl(decisions, marks, "flow_usd_m")
    # day 1: long at 100, +10%, 1 USD to open.  day 2: price falls to 99.
    # day 3: long closed at 121 (+210, 1.21 USD to close), short opened (1 USD), price falls 10% to 108.9 (+100).
    assert daily["pnl"].to_list() == pytest.approx([99.0, -110.0, 317.79])
    assert daily["capital"].to_list() == pytest.approx([1100.0, 990.0, 900.0])
    assert daily["n_trades"].to_list() == [1, 0, 2]


def test_published_backtest_is_reproduced(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(REPO)
    daily = run.daily_results(book.RULES[0], run.load("decisions"), run.load("marks")).filter(
        (pl.col("mode") == "backtest") & (pl.col("date") <= dt.date(2026, 11, 28)))
    assert daily["pnl"].sum() == pytest.approx(1586.12, abs=0.01)
    assert daily["n_trades"].sum() == 155


def test_one_decision_per_session_and_not_before_its_entry_time(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sources, "btc_usd", lambda at: 60_000.0)
    no_decisions = pl.DataFrame(schema=run.TABLES["decisions"])
    sessions = [dt.date(2026, 11, day) for day in (23, 24, 25, 27, 30)]            # the newest is a Monday
    flows = pl.DataFrame({"flow_date": sessions, "flow_usd_m": [-569.7, -231.4, -453.0, -389.0, 120.0]})
    assert run.decide(no_decisions, flows, dt.datetime(2026, 12, 1, 14, 0)).height == 0     # 09:00 in New York: too early
    decided = run.decide(no_decisions, flows, dt.datetime(2026, 12, 1, 14, 40))
    assert decided.row(0, named=True) == {"decided_utc": dt.datetime(2026, 12, 1, 14, 40), "mode": "paper", "flow_date": sessions[-1],
                                          "flow_usd_m": 120.0, "flow_5d_usd_m": pytest.approx(-1523.1), "btc_usd": 60_000.0}
    assert run.decide(decided, flows, dt.datetime(2026, 12, 1, 17, 40)).height == 1         # the same session is not decided twice
