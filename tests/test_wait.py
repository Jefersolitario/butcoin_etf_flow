"""When a run waits for the next entry time: New York's clock, weekends, and entries already passed."""
from __future__ import annotations

import datetime as dt

import pytest

from etf_flow import book, wait


@pytest.mark.parametrize(("now", "entry"), [
    (dt.datetime(2026, 12, 9, 4, 30), dt.datetime(2026, 12, 9, 14, 30)),     # Wednesday, winter: 10 hours ahead, wait
    (dt.datetime(2026, 12, 9, 14, 30), None),                                # entry just passed: the next is tomorrow
    (dt.datetime(2026, 12, 9, 2, 0), None),                                  # 12.5 hours ahead: too far
    (dt.datetime(2026, 7, 8, 3, 0), dt.datetime(2026, 7, 8, 13, 30)),        # summer: 09:30 New York is 13:30 UTC
    (dt.datetime(2026, 12, 12, 6, 44), dt.datetime(2026, 12, 12, 14, 30)),   # Saturday, for Friday's session
    (dt.datetime(2026, 12, 13, 6, 0), None),                                 # Sunday: no session on Saturday
    (dt.datetime(2026, 12, 14, 20, 0), None),                                # Monday evening: Tuesday's entry is 18.5 hours off
    (dt.datetime(2026, 3, 10, 3, 0), dt.datetime(2026, 3, 10, 13, 30)),      # the Tuesday after the clocks change in New York
])
def test_a_run_waits_only_for_an_entry_less_than_11_hours_away(now: dt.datetime, entry: dt.datetime | None) -> None:
    assert wait.entry_to_wait_for(now) == entry


def test_next_entry_skips_sunday_and_monday() -> None:
    assert book.next_entry(dt.datetime(2026, 12, 12, 15, 0)) == dt.datetime(2026, 12, 15, 14, 30)   # Saturday after entry
