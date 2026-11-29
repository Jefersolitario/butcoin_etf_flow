"""Independent recomputation with pandas + statsmodels straight from the raw CSV files.
Shares no code with the pipeline (no import of stats.py, b1..b4).

usage: c2_independent_check.py SNAPSHOT_CSV TRANSCRIBED_CSV HIST_CSV_GZ UPDATES_CSV OWNER_DAILY_CSV RESULTS_DIR
"""
import sys

import numpy as np
import pandas as pd
import statsmodels.api as sm

snap, trans, hist, upd, owner_csv, out_dir = sys.argv[1:7]
out = []


def say(s=""):
    print(s)
    out.append(s)


fl = pd.concat([pd.read_csv(snap), pd.read_csv(trans)], ignore_index=True)
fl["Date"] = pd.to_datetime(fl["Date"])
fl = fl.sort_values("Date").reset_index(drop=True)

px = pd.concat([pd.read_csv(hist).query("timestamp >= 1701388800"), pd.read_csv(upd)], ignore_index=True)
px = px.drop_duplicates("timestamp").set_index("timestamp")["close"]
# index the minute by its END time, in New York time
px.index = pd.to_datetime(px.index + 60, unit="s", utc=True).tz_convert("America/New_York")


def at(ts):
    return px.get(ts, np.nan)


t16 = [pd.Timestamp(d.date()).tz_localize("America/New_York") + pd.Timedelta(hours=16) for d in fl["Date"]]
te1 = [(pd.Timestamp(d.date()) + pd.Timedelta(days=1)).tz_localize("America/New_York") + pd.Timedelta(hours=9, minutes=30)
       for d in fl["Date"]]
fl["p16"] = [at(t) for t in t16]
fl["pe1"] = [at(t) for t in te1]
assert fl[["p16", "pe1"]].notna().all().all()
fl["r"] = np.log(fl["p16"]).diff()
F = fl["Total"]

# 1. correlations
say("1. correlations of flow with the return of day t-1, t, t+1")
say(f"   {F.corr(fl['r'].shift(1)):.4f}  {F.corr(fl['r']):.4f}  {F.corr(fl['r'].shift(-1)):.4f}")

# 2. regression flow_z -> next-day return at E1, HAC 5 lags
sd60 = F.shift(1).rolling(60, min_periods=20).std()
fl["flow_z"] = F / sd60
fl["fwd1"] = np.log(fl["pe1"].shift(-1) / fl["pe1"])
d = fl.dropna(subset=["flow_z", "fwd1"])
m = sm.OLS(d["fwd1"], sm.add_constant(d["flow_z"])).fit(cov_type="HAC", cov_kwds={"maxlags": 5})
say(f"2. flow_z -> next day at E1: slope {m.params['flow_z'] * 100:.4f}%  t {m.tvalues['flow_z']:.4f}  n {int(m.nobs)}")
fl["fwd1_e0"] = np.log(fl["p16"].shift(-1) / fl["p16"])
d0 = fl.dropna(subset=["flow_z", "fwd1_e0"])
m0 = sm.OLS(d0["fwd1_e0"], sm.add_constant(d0["flow_z"])).fit(cov_type="HAC", cov_kwds={"maxlags": 5})
say(f"   flow_z -> next day at E0: slope {m0.params['flow_z'] * 100:.4f}%  t {m0.tvalues['flow_z']:.4f}  n {int(m0.nobs)}")

# 3. rules R1 and R3, long/short, 10 bps a side, E1 grid
ret = (fl["pe1"].shift(-1) / fl["pe1"] - 1).iloc[:-1].to_numpy()


def rule(pos, label):
    pos = pos.iloc[:-1].to_numpy(dtype=float)
    first = int(np.argmax(~np.isnan(pos)))
    pos, rr = pos[first:], ret[first:]
    prev = np.r_[0.0, pos[:-1]]
    pnl = 1000 * (pos * rr - np.abs(pos - prev) * 0.001)
    eq = np.cumsum(pnl)
    dd = (eq - np.maximum.accumulate(np.r_[0.0, eq])[1:]).min()
    sh = pnl.mean() / pnl.std(ddof=1) * np.sqrt(252)
    say(f"3. {label}: Sharpe {sh:.4f}  ann return {pnl.mean() / 1000 * 252 * 100:.2f}%  total {eq[-1]:.1f} USD  "
        f"max DD {dd:.1f}  trades {int((pos != prev).sum())}  days {len(pnl)}")
    return pnl


sign = np.sign(F).where(sd60.notna())
rule(sign, "R1 sign")
f5 = F.rolling(5).sum()
sd5 = f5.shift(1).rolling(60, min_periods=20).std()
p3 = rule(np.sign(f5).where(sd5.notna()), "R3 trend5")
bh = pd.Series(1.0, index=fl.index).where(sd60.notna())
rule(bh, "buy-and-hold (R1 grid)")

# 4. minute data against the owner's stored daily closes (UTC day close)
own = pd.read_csv(owner_csv)
own = own[own["date"] >= "2024-01-11"].copy()
utc = px.copy()
utc.index = utc.index.tz_convert("UTC")
own["bitstamp"] = [utc.get(pd.Timestamp(x, tz="UTC") + pd.Timedelta(days=1), np.nan) for x in own["date"]]
own = own.dropna(subset=["bitstamp"])
gap = (own["bitstamp"] / own["close"] - 1) * 1e4
say(f"4. Bitstamp minute close at 00:00 UTC against the owner's stored daily closes: {len(own)} days, "
    f"median |gap| {gap.abs().median():.1f} bps, 99th pct {gap.abs().quantile(0.99):.1f} bps, max {gap.abs().max():.1f} bps; "
    f"daily-return correlation {np.log(own['bitstamp']).diff().corr(np.log(own['close']).diff()):.5f}")
open(f"{out_dir}/independent_check.txt", "w").write("\n".join(out) + "\n")
