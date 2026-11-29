"""One-off: export the study's history into the paper trader's data files (decisions and marks before the paper start).

usage: p1_export_history.py PANEL_PARQUET HIST_CSV_GZ UPDATES_CSV REPO_DIR
"""
import sys
from datetime import date, datetime, timedelta, timezone

import polars as pl

panel_path, hist_path, upd_path, repo = sys.argv[1:5]
sys.path.insert(0, f"{repo}/src")
from etf_flow import book, run  # noqa: E402

panel = pl.read_parquet(panel_path).sort("Date")
FIRST_FLOW_DAY = date(2024, 2, 15)          # first session of the study's 5-day rule
flows = panel.select(flow_date="Date", flow_usd_m=pl.col("Total").round(1), btc_usd="p_e1").with_columns(
    flow_5d_usd_m=pl.col("flow_usd_m").rolling_sum(5).round(1))
decisions = flows.filter(pl.col("flow_date") >= FIRST_FLOW_DAY).select(
    decided_utc=pl.col("flow_date").map_elements(book.entry_time, return_dtype=pl.Datetime("us")),
    mode=pl.lit("backtest"), flow_date="flow_date", flow_usd_m="flow_usd_m", flow_5d_usd_m="flow_5d_usd_m", btc_usd="btc_usd",
).cast(run.TABLES["decisions"])

START = int(datetime(2024, 2, 1, tzinfo=timezone.utc).timestamp())
schema = {"timestamp": pl.Int64, "close": pl.Float64}
px = pl.concat([pl.read_csv(hist_path, columns=["timestamp", "close"], schema_overrides=schema).filter(pl.col("timestamp") >= START),
                pl.read_csv(upd_path, columns=["timestamp", "close"], schema_overrides=schema)]).unique("timestamp").sort("timestamp")
close_at = dict(zip((px["timestamp"] + 60).to_list(), px["close"].to_list()))      # keyed by the minute's END
first_day = decisions["decided_utc"].min().date()
days, closes = [], []
day = first_day
while True:
    end = int(datetime.combine(day + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc).timestamp())
    if end not in close_at:
        break
    days.append(day); closes.append(close_at[end]); day += timedelta(days=1)
marks = pl.DataFrame({"date": days, "btc_usd": closes}, schema=run.TABLES["marks"])
# the decisions' fill prices must be the minute closes too
chk = decisions.with_columns(ts=pl.col("decided_utc").dt.replace_time_zone("UTC").dt.epoch("s")).with_columns(
    px=pl.col("ts").replace_strict(close_at, default=None))
assert (chk["px"] == chk["btc_usd"]).all()
decisions.write_csv(f"{repo}/data/decisions.csv")
marks.write_csv(f"{repo}/data/marks.csv")
pl.DataFrame(schema=run.TABLES["flow_log"]).write_csv(f"{repo}/data/flow_log.csv")
print(decisions.head(2), decisions.tail(2), marks.head(1), marks.tail(2), sep="\n")
print("decisions", decisions.height, "marks", marks.height)
