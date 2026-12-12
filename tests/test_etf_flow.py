"""The book and the job's decision logic, against hand-computed cases and the published history."""
from __future__ import annotations

import datetime as dt
import json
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
    no_log = pl.DataFrame(schema=run.TABLES["flow_log"])
    sessions = [dt.date(2026, 11, day) for day in (23, 24, 25, 27, 30)]            # the newest is a Monday
    flows = pl.DataFrame({"flow_date": sessions, "flow_usd_m": [-569.7, -231.4, -453.0, -389.0, 120.0]})
    friday = pl.DataFrame({"decided_utc": [dt.datetime(2026, 11, 30, 8, 44)], "mode": ["paper"], "flow_date": [sessions[-2]],
                           "flow_usd_m": [-389.0], "flow_5d_usd_m": [-2312.6], "btc_usd": [59_473.89]}, schema=run.TABLES["decisions"])
    assert run.decide(friday, flows, no_log, dt.datetime(2026, 12, 1, 14, 0)).height == 1     # 09:00 in New York: too early
    decided = run.decide(friday, flows, no_log, dt.datetime(2026, 12, 1, 14, 40))
    assert decided.row(-1, named=True) == {"decided_utc": dt.datetime(2026, 12, 1, 14, 40), "mode": "paper", "flow_date": sessions[-1],
                                           "flow_usd_m": 120.0, "flow_5d_usd_m": pytest.approx(-1523.1), "btc_usd": 60_000.0}
    assert run.decide(decided, flows, no_log, dt.datetime(2026, 12, 1, 17, 40)).height == 2         # the same session is not decided twice


def test_a_session_published_late_is_still_traded(monkeypatch: pytest.MonkeyPatch) -> None:
    """7 to 10 Dec 2026: Monday's flow appeared on Wednesday morning, together with Tuesday's, before Tuesday's entry time."""
    monkeypatch.setattr(sources, "btc_usd", lambda at: 50_000.0)
    day = lambda d: dt.date(2026, 12, d)    # noqa: E731
    flow_log = pl.DataFrame({"seen_utc": [dt.datetime(2026, 12, d) for d in (2, 3, 4, 5)] + [dt.datetime(2026, 12, 9, 11, 44)] * 2,
                             "flow_date": [day(d) for d in (1, 2, 3, 4, 7, 8)],
                             "flow_usd_m": [-314.4, 190.2, -715.6, -535.6, 213.9, 418.1]}, schema=run.TABLES["flow_log"])
    flows = flow_log.tail(5).select("flow_date", "flow_usd_m")                      # the source's five sessions, 2 to 8 Dec
    decisions = pl.DataFrame({"decided_utc": [dt.datetime(2026, 12, 5, 21, 27)], "mode": ["paper"], "flow_date": [day(4)],
                              "flow_usd_m": [-535.6], "flow_5d_usd_m": [-1798.9], "btc_usd": [43_498.2]}, schema=run.TABLES["decisions"])
    decided = run.decide(decisions, flows, flow_log, dt.datetime(2026, 12, 9, 11, 44))    # 8 Dec is not due until 14:30
    assert decided.row(-1, named=True) == {"decided_utc": dt.datetime(2026, 12, 9, 11, 44), "mode": "paper", "flow_date": day(7),
                                           "flow_usd_m": 213.9, "flow_5d_usd_m": pytest.approx(-1161.5), "btc_usd": 50_000.0}
    assert run.decide(decided, flows, flow_log, dt.datetime(2026, 12, 9, 12, 40)).height == decided.height   # one per session
    later = run.decide(decided, flows, flow_log, dt.datetime(2026, 12, 10, 4, 30))
    assert later.row(-1, named=True)["flow_date"] == day(8) and later["flow_5d_usd_m"][-1] == pytest.approx(-429.0)


def test_binance_ids_reprice_the_backtest_and_carry_the_paper_days_over(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(REPO)
    assert json.loads(Path("results/index.json").read_text())["strategies"] == ["etf_flow_5d_binance", "etf_flow_1d_binance"]
    decisions, marks = run.on_binance(run.load("decisions"), run.load("marks"))
    assert decisions.filter(mode="paper").equals(run.load("decisions").filter(mode="paper"))    # paper prices as traded
    for rule in book.RULES:
        daily = run.daily_results(rule, decisions, marks)
        archived = pl.read_parquet(run.RESULTS / run.former_id(rule) / "daily.parquet")
        carried = daily.join(archived.filter(mode="paper"), on=["date", "mode"], how="semi")
        assert carried.equals(archived.filter(mode="paper"))                    # every published paper day, unchanged
        assert daily.filter(mode="backtest").height == archived.filter(mode="backtest").height
        run.keep_history(run.RESULTS / rule.id / "daily.parquet", daily)       # what is published is what the code gives
    backtest_5d = run.daily_results(book.RULES[0], decisions, marks).filter(mode="backtest")
    assert backtest_5d["pnl"].sum() == pytest.approx(1581.39, abs=0.01) and backtest_5d["n_trades"].sum() == 155


def test_keep_history_protects_the_new_ids(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(REPO)
    published = tmp_path / "daily.parquet"
    pl.read_parquet(run.RESULTS / "etf_flow_1d_binance" / "daily.parquet").write_parquet(published)
    daily = run.daily_results(book.RULES[1], *run.on_binance(run.load("decisions"), run.load("marks")))
    with pytest.raises(RuntimeError, match="would change"):
        run.keep_history(published, daily.with_columns(pnl=pl.col("pnl") + (pl.col("date") == dt.date(2026, 12, 1)) * 0.02))


def test_only_the_five_day_rule_is_in_the_portfolio():
    """The role is per rule: the dashboard adds a `portfolio` rule to its totals and only shows a `monitor` one."""
    assert {rule.id: rule.role for rule in book.RULES} == {"etf_flow_5d_binance": "portfolio", "etf_flow_1d_binance": "monitor"}
