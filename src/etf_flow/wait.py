"""Tell the workflow whether to wait for the next entry time and do the pass again then.

    python -m etf_flow.wait >> "$GITHUB_OUTPUT"     # prints entry=<unix time>, or nothing

GitHub starts scheduled runs hours late, so a run that comes before the entry time waits for it,
in at most two chained jobs of 5.5 hours. A later entry is left to the next scheduled run.
"""
from __future__ import annotations

import datetime as dt

from etf_flow import book

MAX_WAIT = dt.timedelta(hours=11)


def entry_to_wait_for(now: dt.datetime) -> dt.datetime | None:
    """The next entry time (naive UTC) if it is at most `MAX_WAIT` after `now`, else None."""
    entry = book.next_entry(now)
    return entry if entry - now <= MAX_WAIT else None


if __name__ == "__main__":
    entry = entry_to_wait_for(dt.datetime.now(dt.timezone.utc).replace(tzinfo=None))
    if entry is not None:
        print(f"entry={int(entry.replace(tzinfo=dt.timezone.utc).timestamp())}")
