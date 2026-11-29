"""Review, part 3: the result split by the kind of holding period (ordinary 24-hour day against weekend or holiday).
Post hoc.

usage: r3_weekend.py PANEL_PARQUET SIGNALS_PARQUET HIST_CSV_GZ UPDATES_CSV RESULTS_DIR SCRIPTS_DIR
"""
import sys
from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

import numpy as np
import polars as pl
from scipy import stats as sst

panel_path, sig_path, hist_path, upd_path, out_dir, scripts_dir = sys.argv[1:7]
sys.path.insert(0, scripts_dir)
from stats import nw_ols, rule_pnl  # noqa: E402

ET = ZoneInfo("America/New_York")
lines = []


def say(s=""):
    print(s)
    lines.append(s)


panel = pl.read_parquet(panel_path).sort("Date")
sig = pl.read_parquet(sig_path).sort("Date")
n = panel.height
D = panel["Date"].to_list()
flow = panel["Total"].to_numpy()
p16 = panel["p16"].to_numpy()
pe1 = panel["p_e1"].to_numpy()
tse1 = panel["ts_e1"].to_numpy()
fz = sig["flow_z"].to_numpy()
rday = sig["r_day"].to_numpy()
yv = sig["fwd_e1_h1"].to_numpy()                     # E1(t) -> E1(t+1), log
ret = pe1[1:] / pe1[:-1] - 1.0
hours = np.concatenate([np.diff(tse1) / 3600, [np.nan]])
long_p = hours > 30                                   # weekend or holiday inside the period
valid = ~np.isnan(fz) & ~np.isnan(yv)

START = int(datetime(2023, 12, 1, tzinfo=timezone.utc).timestamp())
schema = {"timestamp": pl.Int64, "close": pl.Float64}
px = pl.concat([pl.read_csv(hist_path, columns=["timestamp", "close"], schema_overrides=schema).filter(pl.col("timestamp") >= START),
                pl.read_csv(upd_path, columns=["timestamp", "close"], schema_overrides=schema)]).unique("timestamp").sort("timestamp")
close_by_ts = dict(zip(px["timestamp"].to_list(), px["close"].to_list()))


def P(ts):
    return close_by_ts.get(int(ts) - 60, np.nan)


def tstat(x):
    return x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))


def sharpe(x):
    return x.mean() / x.std(ddof=1) * np.sqrt(252)


# ------------------------------------------------------------------ 1. the pre-registered one-day test by kind of period
say("== 1. The surviving test (flow_z -> return from one entry to the next) by kind of period")
for lab, m in (("all periods", valid), ("ordinary 24-hour periods", valid & ~long_p), ("periods with a weekend or holiday", valid & long_p)):
    s, t, nn, _ = nw_ols(yv[m], fz[m], 5)
    sg = np.sign(flow[m]) * yv[m] * 1e4
    say(f"   {lab:<34} n {nn:>4}  slope {s * 100:+.3f}% per sd (t {t:.2f})   mean in the flow's direction {sg.mean():+.1f} bps (t {tstat(sg):.2f}), "
        f"median {np.median(sg):+.1f}, right direction {np.mean(sg > 0):.1%}")
say(f"   average length: ordinary {np.nanmean(hours[valid & ~long_p]):.0f} h, weekend or holiday {np.nanmean(hours[valid & long_p]):.0f} h; "
    f"per 24 hours the drift is {np.mean(np.sign(flow[valid & ~long_p]) * yv[valid & ~long_p]) * 1e4:.1f} bps against "
    f"{np.mean(np.sign(flow[valid & long_p]) * yv[valid & long_p]) * 1e4 / (np.nanmean(hours[valid & long_p]) / 24):.1f} bps")
x = np.sign(flow[valid]) * yv[valid]
a, b = x[~long_p[valid]], x[long_p[valid]]
say(f"   difference between the two kinds (Welch t on the mean): {sst.ttest_ind(b, a, equal_var=False).statistic:.2f}")

# ------------------------------------------------------------------ 2. the rules by kind of period
say()
say("== 2. Rule PnL by kind of period (E1, long/short, 10 bps a side, USD on 1,000)")


def ksum(x, k):
    o = np.full(n, np.nan)
    for i in range(k - 1, n):
        o[i] = x[i - k + 1:i + 1].sum()
    return o


FIRST = int(np.argmax(~np.isnan(sig["flow5_z"].to_numpy())))
lp = long_p[:-1][FIRST:]
for lab, pf in (("R1 sign", np.sign(flow)), ("R3 5-day sum", np.sign(ksum(flow, 5)))):
    pos = pf[:-1][FIRST:]
    rr = ret[FIRST:]
    pnl = rule_pnl(pos, rr, 10.0)
    gross = rule_pnl(pos, rr, 0.0)
    say(f"   {lab:<13} ordinary: {int((~lp).sum())} periods, net {pnl[~lp].sum():+.0f} (gross {gross[~lp].sum():+.0f}), {pnl[~lp].mean():+.2f} a period, Sharpe of these alone {sharpe(pnl[~lp]):.2f}")
    say(f"   {'':<13} weekend/holiday: {int(lp.sum())} periods, net {pnl[lp].sum():+.0f} (gross {gross[lp].sum():+.0f}), {pnl[lp].mean():+.2f} a period, Sharpe of these alone {sharpe(pnl[lp]):.2f}")
    yrs = np.array([d.year for d in D[:-1]][FIRST:])
    say(f"   {'':<13} weekend/holiday net by year: " + ", ".join(f"{y} {pnl[lp & (yrs == y)].sum():+.0f}" for y in (2024, 2025, 2026))
        + " | ordinary net by year: " + ", ".join(f"{y} {pnl[~lp & (yrs == y)].sum():+.0f}" for y in (2024, 2025, 2026)))
    if lab.startswith("R3"):
        o = np.argsort(pnl)[::-1][:10]
        say(f"   {'':<13} of R3's 10 best periods, {int(lp[o].sum())} contain a weekend or holiday; their dates: "
            + ", ".join(f"{D[FIRST + i]:%Y-%m-%d}{'*' if lp[i] else ''}" for i in sorted(o)))

# ------------------------------------------------------------------ 3. the weekend leg itself
say()
say("== 3. The wait while US markets are shut: 09:30 ET of the day after the flow -> 09:30 ET of the next session")
nxt_open = np.array([P(int(datetime.combine(d, time(9, 30), tzinfo=ET).timestamp())) for d in D])
w = np.full(n, np.nan)
w[:-1] = np.log(nxt_open[1:] / pe1[:-1])
m = valid & long_p & ~np.isnan(w)
sgn = np.sign(flow)
x = sgn[m] * w[m] * 1e4
yrs_all = np.array([d.year for d in D])
say(f"   {int(m.sum())} waits: mean in the flow's direction {x.mean():+.1f} bps (t {tstat(x):.2f}), median {np.median(x):+.1f}, right direction {np.mean(x > 0):.1%}")
say("   by year: " + ", ".join(f"{y}: {(sgn[m & (yrs_all == y)] * w[m & (yrs_all == y)]).mean() * 1e4:+.1f} bps (n {int((m & (yrs_all == y)).sum())}, t {tstat(sgn[m & (yrs_all == y)] * w[m & (yrs_all == y)]):.1f})" for y in (2024, 2025, 2026)))
for lab, mm in (("after inflow days", m & (flow > 0)), ("after outflow days", m & (flow < 0))):
    say(f"   {lab}: n {int(mm.sum())}, mean raw return {w[mm].mean() * 1e4:+.1f} bps, median {np.median(w[mm]) * 1e4:+.1f}")
srt = np.sort(x)[::-1]
say(f"   total {x.sum():.0f} bps; the 5 best waits {srt[:5].sum():.0f}, the 5 worst {srt[-5:].sum():.0f}; mean without the 5 best {srt[5:].mean():+.1f} bps (t {tstat(srt[5:]):.2f}); "
    f"without the 5 best and 5 worst {srt[5:-5].mean():+.1f} (t {tstat(srt[5:-5]):.2f})")
idx = np.where(m)[0]
top = idx[np.argsort(x)[::-1][:5]]
say("   the 5 best: " + "; ".join(f"{D[i]:%Y-%m-%d} flow {flow[i]:+.0f}, weekend {w[i] * 100:+.1f}%" for i in top))
# placebo: shuffle the flow signs among the long periods only
rng = np.random.default_rng(9)
obs = x.mean()
dr = np.array([(rng.permutation(sgn[m]) * w[m]).mean() * 1e4 for _ in range(20000)])
say(f"   permutation of the flow signs among these waits (20,000 draws): p {(1 + np.sum(dr >= obs)) / 20001:.4f} one-sided")
# rotation among the long periods (keeps the persistence of the sign)
s_m, w_m = sgn[m], w[m]
rot = np.array([(np.roll(s_m, k) * w_m).mean() * 1e4 for k in range(5, len(s_m) - 4)])
say(f"   rotation of the signs among these waits by 5 or more: p {(1 + np.sum(rot >= obs)) / (1 + len(rot)):.4f} one-sided")

# is it the flow or the price?
say("   weekend return against what was known on Friday night (Newey-West 3 lags):")
r_fri = rday                                                # 16:00 Thu -> 16:00 Fri
r_wk = np.full(n, np.nan); r_wk[5:] = np.log(p16[5:] / p16[:-5])
gap = np.log(pe1 / p16)                                     # Fri 16:00 -> Sat 09:30
for lab, cols in (("flow_z alone", [fz]), ("Friday's return alone", [r_fri]), ("5-day return alone", [r_wk]), ("Fri 16:00 -> Sat 09:30 return alone", [gap]),
                  ("flow_z + Friday's return + 5-day return + Fri-night return", [fz, r_fri, r_wk, gap])):
    ok = m & ~np.isnan(np.column_stack(cols)).any(axis=1)
    X = np.column_stack([np.ones(ok.sum())] + [c[ok] for c in cols])
    yy = w[ok]
    xi = np.linalg.inv(X.T @ X)
    bb = xi @ X.T @ yy
    u = yy - X @ bb
    xu = X * u[:, None]
    S = xu.T @ xu
    for l in range(1, 4):
        G = xu[l:].T @ xu[:-l]
        S += (1 - l / 4) * (G + G.T)
    tt = bb / np.sqrt(np.diag(xi @ S @ xi))
    say(f"     {lab:<58} t: " + ", ".join(f"{t:+.2f}" for t in tt[1:]) + f"  (n {int(ok.sum())})")
for lab, sg in (("sign of Friday's return", np.sign(r_fri)), ("sign of the 5-day return", np.sign(r_wk)), ("sign of the flow", sgn),
                ("sign of the 5-day flow sum", np.sign(ksum(flow, 5)))):
    ok = m & ~np.isnan(sg)
    v = sg[ok] * w[ok] * 1e4
    say(f"     weekend return in the direction of the {lab}: {v.mean():+.1f} bps (t {tstat(v):.2f}, n {len(v)})")

# ------------------------------------------------------------------ 4. ordinary days: is there anything after costs?
say()
say("== 4. Ordinary 24-hour days: drift in the flow's direction from different entry times to the next 09:30 ET entry")
mo = valid & ~long_p
for lab, dh in (("00:00 ET", -9.5), ("02:00 ET", -7.5), ("04:00 ET", -5.5), ("09:30 ET", 0.0)):
    pp = np.array([P(t + dh * 3600) for t in tse1])
    v = np.full(n, np.nan); v[:-1] = np.log(pe1[1:] / pp[:-1])
    ok = mo & ~np.isnan(v)
    xx = sgn[ok] * v[ok] * 1e4
    say(f"   entry {lab}: {xx.mean():+.1f} bps (t {tstat(xx):.2f}, n {len(xx)})")
flip = np.mean(np.sign(flow[1:]) != np.sign(flow[:-1]))
say(f"   the flow changes sign on {flip:.0%} of days, so a rule that follows the sign pays about {flip * 20:.1f} bps a day in costs at 10 bps a side")
open(f"{out_dir}/review_weekend.txt", "w").write("\n".join(lines) + "\n")
