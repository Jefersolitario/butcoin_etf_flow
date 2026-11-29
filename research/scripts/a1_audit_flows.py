"""Audit and assemble the daily ETF flow table. No returns are computed here.

usage: a1_audit_flows.py SNAPSHOT_CSV TRANSCRIBED_CSV OLD_VINTAGE_CSV OUT_PARQUET
"""
import sys
import polars as pl

snap_path, trans_path, old_path, out_path = sys.argv[1:5]
FUNDS = ["IBIT", "FBTC", "BITB", "ARKB", "BTCO", "EZBC", "BRRR", "HODL", "BTCW", "MSBT", "GBTC", "BTC"]


def load(path: str, source: str) -> pl.DataFrame:
    df = pl.read_csv(path, schema_overrides={c: pl.Float64 for c in FUNDS + ["Total"]})
    return df.with_columns(pl.col("Date").str.to_date("%Y-%m-%d"), pl.lit(source).alias("source"))


snap = load(snap_path, "github_snapshot_2026-10-15")
trans = load(trans_path, "transcribed_2026-11-29")
print(f"snapshot : {snap.height} rows  {snap['Date'].min()} .. {snap['Date'].max()}")
print(f"transcr. : {trans.height} rows  {trans['Date'].min()} .. {trans['Date'].max()}")
assert snap["Date"].max() < trans["Date"].min()
flows = pl.concat([snap, trans]).sort("Date")
assert flows["Date"].is_unique().all()

# 1. row sums against the Total column
flows = flows.with_columns(pl.sum_horizontal([pl.col(c).fill_null(0.0) for c in FUNDS]).alias("sum_funds"))
flows = flows.with_columns((pl.col("sum_funds") - pl.col("Total")).alias("sum_gap"))
for src in ["github_snapshot_2026-10-15", "transcribed_2026-11-29"]:
    sub = flows.filter(pl.col("source") == src)
    bad = sub.filter(pl.col("sum_gap").abs() > 0.25)
    print(f"[{src}] rows where funds do not add up to Total (gap > 0.25): {bad.height} of {sub.height}; "
          f"max |gap| {sub['sum_gap'].abs().max():.2f}")
    if bad.height:
        print(bad.select("Date", "Total", "sum_funds", "sum_gap"))

# 2. calendar: weekdays only, gaps
wd = flows.with_columns(pl.col("Date").dt.weekday().alias("wd"))
print("weekend rows:", wd.filter(pl.col("wd") > 5).height)
gaps = flows.with_columns((pl.col("Date") - pl.col("Date").shift(1)).dt.total_days().alias("gap"))
print("calendar gaps of 5+ days:", gaps.filter(pl.col("gap") >= 5).select("Date", "gap").to_dicts())
print("null Totals:", flows["Total"].null_count(), "| zero Totals:", flows.filter(pl.col("Total") == 0).height)

# 3. vintage comparison: totals as published by 2025-05-04 against the 2026-10 snapshot
old = (pl.read_csv(old_path, schema_overrides={"Total": pl.Float64})
       .filter(pl.col("Date").is_not_null())
       .with_columns(pl.col("Date").str.replace("T", "").str.to_date("%Y%m%d"))
       .rename({"Total": "Total_old"}))
cmp = old.join(flows.select("Date", "Total"), on="Date", how="full", coalesce=True).sort("Date")
ov = cmp.filter(pl.col("Total_old").is_not_null() & pl.col("Total").is_not_null())
diff = ov.with_columns((pl.col("Total") - pl.col("Total_old")).alias("d"))
print(f"vintage overlap: {ov.height} days {ov['Date'].min()} .. {ov['Date'].max()}")
for thr in (0.05, 1.0, 10.0, 50.0):
    print(f"  |revision| > {thr:>5}: {diff.filter(pl.col('d').abs() > thr).height}")
print("  sign flips:", diff.filter((pl.col("Total") * pl.col("Total_old")) < 0).height)
print("  largest revisions:")
print(diff.sort(pl.col("d").abs(), descending=True).head(8))
only_old = cmp.filter(pl.col("Total").is_null() & (pl.col("Date") <= old["Date"].max()))
only_new = cmp.filter(pl.col("Total_old").is_null() & (pl.col("Date") <= old["Date"].max()))
print("dates only in old vintage:", only_old["Date"].to_list())
print("dates only in new snapshot (before old vintage end):", only_new["Date"].to_list())

# 4. description of the flow series itself (no prices)
t = flows["Total"]
print(f"Total flow US$m: mean {t.mean():.1f}  sd {t.std():.1f}  median {t.median():.1f}  "
      f"min {t.min():.1f}  max {t.max():.1f}  share positive {(t > 0).mean():.3f}")
print(f"IBIT share of sum |flow|: {flows['IBIT'].abs().sum() / sum(flows[c].abs().sum() for c in FUNDS):.3f}")
ac = [flows.select(pl.corr("Total", pl.col("Total").shift(k))).item() for k in (1, 2, 3, 5)]
print("autocorrelation of Total at lags 1,2,3,5:", [round(a, 3) for a in ac])

flows.select(["Date"] + FUNDS + ["Total", "source"]).write_parquet(out_path)
print("written", out_path, flows.height, "rows")
