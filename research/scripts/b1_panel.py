"""Minute-price audit and the daily panel (flows + prices at fixed New York clock times).

usage: b1_panel.py FLOWS_PARQUET HIST_CSV_GZ UPDATES_CSV OUT_PANEL_PARQUET
"""
import sys
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import polars as pl

flows_path, hist_path, upd_path, out_path = sys.argv[1:5]
ET = ZoneInfo("America/New_York")
UTC = ZoneInfo("UTC")
START = int(datetime(2023, 12, 1, tzinfo=UTC).timestamp())

schema = {"timestamp": pl.Int64, "open": pl.Float64, "high": pl.Float64, "low": pl.Float64,
          "close": pl.Float64, "volume": pl.Float64}
hist = pl.read_csv(hist_path, schema_overrides=schema).filter(pl.col("timestamp") >= START)
upd = pl.read_csv(upd_path, schema_overrides=schema)
print(f"historical (from 2023-12): {hist.height} rows, last ts {hist['timestamp'].max()}")
print(f"updates: {upd.height} rows, {upd['timestamp'].min()} .. {upd['timestamp'].max()}")
ov = hist.join(upd, on="timestamp", how="inner", suffix="_u")
print(f"overlap rows between the two files: {ov.height}; of which close differs: "
      f"{ov.filter(pl.col('close') != pl.col('close_u')).height}")
px = pl.concat([hist, upd.filter(pl.col("timestamp") > hist["timestamp"].max())]).sort("timestamp")
assert px["timestamp"].is_unique().all()
step = px["timestamp"].diff().drop_nulls()
print(f"minutes: {px.height}; steps != 60s: {(step != 60).sum()}; "
      f"zero-volume share: {(px['volume'] == 0).mean():.4f}")
# longest flat (zero-volume) runs since 2024
z = px.filter(pl.col("timestamp") >= int(datetime(2024, 1, 1, tzinfo=UTC).timestamp()))
z = z.with_columns((pl.col("volume") > 0).cum_sum().alias("grp"))
runs = (z.filter(pl.col("volume") == 0).group_by("grp")
        .agg(pl.len().alias("n"), pl.col("timestamp").min().alias("t0")).sort("n", descending=True).head(5))
print("longest zero-volume runs since 2024 (minutes, start UTC):",
      [(r["n"], datetime.fromtimestamp(r["t0"], UTC).strftime("%Y-%m-%d %H:%M")) for r in runs.to_dicts()])
print("price range since 2024:", z["close"].min(), z["close"].max())

close_by_ts = dict(zip(px["timestamp"].to_list(), px["close"].to_list()))


def price_at(dt_et: datetime) -> float | None:
    """Close of the minute ending at dt_et (candle timestamps are UTC open times)."""
    ts = int(dt_et.astimezone(UTC).timestamp()) - 60
    return close_by_ts.get(ts)


flows = pl.read_parquet(flows_path).sort("Date")
days: list[date] = flows["Date"].to_list()
LADDER_H = [0, 2, 4, 6, 8, 10, 12]
rows = []
for d in days:
    t16 = datetime.combine(d, time(16, 0), tzinfo=ET)
    e1 = datetime.combine(d + timedelta(days=1), time(9, 30), tzinfo=ET)
    row = {"Date": d, "p16": price_at(t16), "p_e1": price_at(e1),
           "ts16": int(t16.astimezone(UTC).timestamp()), "ts_e1": int(e1.astimezone(UTC).timestamp())}
    for h in LADDER_H:
        # wall-clock hours after the 16:00 ET cut-off, computed in UTC so DST nights stay exact
        row[f"p16_plus{h}h"] = close_by_ts.get(row["ts16"] + h * 3600 - 60)
    rows.append(row)
prices = pl.DataFrame(rows)
print("missing prices per column:", {c: prices[c].null_count() for c in prices.columns if c.startswith("p")})
panel = flows.join(prices, on="Date", how="left").sort("Date")
panel.write_parquet(out_path)
print("panel written:", out_path, panel.height, "rows", panel["Date"].min(), "..", panel["Date"].max())
print(panel.select("Date", "Total", "p16", "p_e1").tail(4))
