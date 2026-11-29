"""Review, part 1: is the code doing what the report says?  (clocks, look-ahead, PnL engine, event-driven rebuild)

usage: r1_code_audit.py PANEL_PARQUET SIGNALS_PARQUET HIST_CSV_GZ UPDATES_CSV RESULTS_DIR SCRIPTS_DIR TMP_DIR
"""
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import polars as pl

panel_path, sig_path, hist_path, upd_path, out_dir, scripts_dir, tmp_dir = sys.argv[1:8]
sys.path.insert(0, scripts_dir)
from stats import rule_metrics, rule_pnl  # noqa: E402

lines = []


def say(s=""):
    print(s)
    lines.append(s)


panel = pl.read_parquet(panel_path).sort("Date")
sig = pl.read_parquet(sig_path).sort("Date")
n = panel.height
D = panel["Date"].to_list()

# ------------------------------------------------------------------ 1. clocks
say("== 1. Clocks")
ts16 = panel["ts16"].to_numpy()
tse1 = panel["ts_e1"].to_numpy()
exp16 = np.array([int((pd.Timestamp(d).tz_localize("America/New_York") + pd.Timedelta(hours=16)).tz_convert("UTC").timestamp())
                  for d in D])
expe1 = np.array([int(((pd.Timestamp(d) + pd.Timedelta(days=1)).tz_localize("America/New_York")
                       + pd.Timedelta(hours=9, minutes=30)).tz_convert("UTC").timestamp()) for d in D])
say(f"  16:00 ET stamps equal to a pandas recomputation: {int((ts16 == exp16).sum())} of {n}")
say(f"  09:30 ET next-day stamps equal to a pandas recomputation: {int((tse1 == expe1).sum())} of {n}")
gap = tse1 - ts16
say(f"  E1 minus the 16:00 cut-off: min {gap.min() / 3600:.2f} h, max {gap.max() / 3600:.2f} h")
say(f"  E1(t) before 16:00 ET of the next trading day on all days: {bool((tse1[:-1] < ts16[1:]).all())}")
say(f"  E1 strictly increasing: {bool((np.diff(tse1) > 0).all())}; shortest step {np.diff(tse1).min() / 3600:.1f} h, longest {np.diff(tse1).max() / 3600:.1f} h")
wd = np.array([d.weekday() for d in D])
step_h = np.diff(tse1) / 3600
say("  length of the holding period after a flow day, by weekday of the flow (hours, share of days):")
for w, name in enumerate(["Mon", "Tue", "Wed", "Thu", "Fri"]):
    v = step_h[wd[:-1] == w]
    vals, cnt = np.unique(np.round(v), return_counts=True)
    say(f"    {name}: " + ", ".join(f"{int(a)}h x{c}" for a, c in zip(vals, cnt)))
for d in ("2024-03-08", "2024-03-11", "2024-11-01", "2024-11-04", "2026-11-25", "2026-11-27"):
    i = [str(x) for x in D].index(d)
    say(f"    {d} ({['Mon','Tue','Wed','Thu','Fri'][wd[i]]}): cut-off {datetime.fromtimestamp(ts16[i], timezone.utc):%a %H:%M} UTC, "
        f"entry {datetime.fromtimestamp(tse1[i], timezone.utc):%a %d %b %H:%M} UTC")

# ------------------------------------------------------------------ 2. look-ahead by perturbation
say()
say("== 2. Look-ahead test: scramble everything after day T, rebuild the signals, compare days up to T")
rng = np.random.default_rng(3)
SIGS = ["flow_z", "flow_sign", "resid", "resid_z", "flow5", "flow5_z"]
price_cols = [c for c in panel.columns if c.startswith("p")]
base = sig.select(SIGS).to_numpy()
worst = 0.0
for T in (150, 300, 450, 600, 700):
    pert = panel.to_pandas()
    m_after = np.arange(n) > T
    pert.loc[m_after, "Total"] = rng.normal(0, 400, m_after.sum())
    for c in price_cols:
        # the day-T signal may use p16 up to day T only; p_e1 and the ladder of day T come after the cut-off
        mm = (np.arange(n) > T) if c in ("p16", "p16_plus0h") else (np.arange(n) >= T)
        pert.loc[mm, c] = pert.loc[mm, c] * np.exp(rng.normal(0, 0.05, mm.sum()))
    pth, out = f"{tmp_dir}/panel_pert.parquet", f"{tmp_dir}/sig_pert.parquet"
    pl.from_pandas(pert).with_columns(pl.col("Date").cast(pl.Date)).write_parquet(pth)
    subprocess.run([sys.executable, "-I", f"{scripts_dir}/b2_signals.py", pth, out], check=True, capture_output=True)
    new = pl.read_parquet(out).sort("Date").select(SIGS).to_numpy()
    a, b = base[:T + 1], new[:T + 1]
    same_nan = np.array_equal(np.isnan(a), np.isnan(b))
    diff = np.nanmax(np.abs(a - b)) if same_nan else np.inf
    changed_after = np.nanmax(np.abs(base[T + 1:] - new[T + 1:])) if T + 1 < n else 0.0
    worst = max(worst, diff)
    say(f"  T = day {T} ({D[T]}): largest change in any signal on days <= T: {diff:.2e}; "
        f"(signals after T did change: {changed_after > 1e-6})")
say(f"  verdict: {'no signal uses information from after its own day' if worst < 1e-9 else 'LOOK-AHEAD FOUND'}")

# ------------------------------------------------------------------ 3. PnL engine, known answers
say()
say("== 3. PnL engine against hand-computed cases")
pnl = rule_pnl(np.array([1.0, 1.0, -1.0]), np.array([0.01, -0.02, 0.03]), 10.0)
say(f"  [+1,+1,-1] on returns [+1%,-2%,+3%], 10 bps a side: {np.round(pnl, 4).tolist()}  expected [9.0, -20.0, -32.0]")
pe1 = panel["p_e1"].to_numpy()
ret = pe1[1:] / pe1[:-1] - 1
oracle = np.sign(ret)
say(f"  perfect foresight on the E1 grid (sign of the same period's return): Sharpe {rule_metrics(rule_pnl(oracle, ret, 10.0), oracle)['sharpe']:.1f}"
    f"  (the pre-registered rules reach 0.8 to 1.3, so they are nowhere near a leak of that kind)")
rs = []
for _ in range(2000):
    p = np.sign(rng.standard_normal(len(ret)))
    rs.append(rule_metrics(rule_pnl(p, ret, 10.0), p)["sharpe"])
say(f"  2,000 coin-flip position series, same costs: mean Sharpe {np.mean(rs):.2f}, 95th percentile {np.percentile(rs, 95):.2f}, 99th {np.percentile(rs, 99):.2f}")

# ------------------------------------------------------------------ 4. event-driven rebuild of R1 and R3
say()
say("== 4. Event-driven rebuild from minute prices (fixed BTC quantity per spell, marked every UTC midnight)")
START = int(datetime(2023, 12, 1, tzinfo=timezone.utc).timestamp())
schema = {"timestamp": pl.Int64, "close": pl.Float64}
px = pl.concat([pl.read_csv(hist_path, columns=["timestamp", "close"], schema_overrides=schema).filter(pl.col("timestamp") >= START),
                pl.read_csv(upd_path, columns=["timestamp", "close"], schema_overrides=schema)]).unique("timestamp").sort("timestamp")
close_by_ts = dict(zip(px["timestamp"].to_list(), px["close"].to_list()))


def price_end(ts: int) -> float:
    return close_by_ts[ts - 60]


flow = panel["Total"].to_numpy()
NOTIONAL, COST = 1000.0, 0.001


def simulate(target, first_i, label):
    """target[i] = desired position (+1/0/-1) once day i's table is in; acted on at ts_e1[i]."""
    qty, cash, pos = 0.0, 0.0, 0.0
    trades = []
    events = {int(tse1[i]): float(target[i]) for i in range(first_i, n - 1)}   # last table: no later price to exit on
    t0 = int(tse1[first_i])
    t_end = int(tse1[n - 1])
    mids = []
    d = datetime.fromtimestamp(t0, timezone.utc).replace(hour=0, minute=0, second=0) + timedelta(days=1)
    while int(d.timestamp()) <= t_end:
        mids.append(int(d.timestamp()))
        d += timedelta(days=1)
    stamps = sorted(set(events) | set(mids) | {t_end})
    eq_prev, day_pnl, n_tr = 0.0, [], 0
    for ts in stamps:
        p = price_end(ts)
        if ts in events and events[ts] != pos or ts == t_end and pos != 0 and ts not in events:
            new = events.get(ts, 0.0) if ts != t_end else 0.0
            if qty != 0:                                   # close the old spell
                cash += qty * p - abs(qty) * p * COST
                trades.append((ts, "close", p))
                qty = 0.0
            if new != 0:                                   # open the new one at 1,000 USD
                qty = new * NOTIONAL / p
                cash -= qty * p + abs(qty) * p * COST
                trades.append((ts, "open", p))
            if new != pos:
                n_tr += 1
            pos = new
        if ts in mids or ts == t_end:
            eq = cash + qty * p
            day_pnl.append(eq - eq_prev)
            eq_prev = eq
    day_pnl = np.array(day_pnl)
    sh365 = day_pnl.mean() / day_pnl.std(ddof=1) * np.sqrt(365)
    cum = np.cumsum(day_pnl)
    dd = (cum - np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]).min()
    say(f"  {label}: total {cum[-1]:.0f} USD, Sharpe on UTC-day PnL x sqrt(365) {sh365:.2f}, max drawdown {dd:.0f} USD, "
        f"position changes {n_tr}, calendar days {len(day_pnl)}")
    return day_pnl, trades


sd60 = sig["flow_z"].is_not_nan().to_numpy()
f5 = np.full(n, np.nan)
for i in range(4, n):
    f5[i] = flow[i - 4:i + 1].sum()
first_r3 = int(np.argmax(~np.isnan(sig["flow5_z"].to_numpy())))
first_r1 = int(np.argmax(sd60))
pnl_r3, tr3 = simulate(np.sign(f5), first_r3, "R3 5-day sum, long/short")
pnl_r1, tr1 = simulate(np.sign(flow), first_r1, "R1 sign, long/short     ")
simulate(np.ones(n), first_r3, "buy-and-hold            ")
say("  report (daily re-set to 1,000 USD, Sharpe x sqrt(252) on trading-day periods): R3 1,604 USD and 1.34; R1 1,119 USD and 0.93; buy-and-hold 0.40")
say("  first and last three R3 fills (UTC):")
for ts, kind, p in tr3[:3] + tr3[-3:]:
    say(f"    {datetime.fromtimestamp(ts, timezone.utc):%Y-%m-%d %a %H:%M} {kind:<5} at {p:,.0f}")
pl.DataFrame({"pnl": pnl_r3}).write_csv(f"{out_dir}/review_r3_utc_daily_pnl.csv")
open(f"{out_dir}/review_code_audit.txt", "w").write("\n".join(lines) + "\n")
