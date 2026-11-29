"""Review, part 2: do the conclusions survive when the assumptions are pushed?  All post hoc.

usage: r2_stress.py PANEL_PARQUET SIGNALS_PARQUET HIST_CSV_GZ UPDATES_CSV RESULTS_DIR SCRIPTS_DIR
"""
import sys
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import polars as pl
from scipy import stats as sst

panel_path, sig_path, hist_path, upd_path, out_dir, scripts_dir = sys.argv[1:7]
sys.path.insert(0, scripts_dir)
from stats import nw_ols, rule_metrics, rule_pnl, rule_rotation_p  # noqa: E402

ET = ZoneInfo("America/New_York")
lines = []


def say(s=""):
    print(s)
    lines.append(s)


panel = pl.read_parquet(panel_path).sort("Date")
sig = pl.read_parquet(sig_path).sort("Date")
n = panel.height
D = panel["Date"].to_list()
wd = np.array([d.weekday() for d in D])
flow = panel["Total"].to_numpy()
ibit = panel["IBIT"].to_numpy()
p16 = panel["p16"].to_numpy()
pe1 = panel["p_e1"].to_numpy()
ts16 = panel["ts16"].to_numpy()
tse1 = panel["ts_e1"].to_numpy()
r = sig["r_day"].to_numpy()
fz = sig["flow_z"].to_numpy()
ret_e1 = pe1[1:] / pe1[:-1] - 1.0

START = int(datetime(2023, 12, 1, tzinfo=timezone.utc).timestamp())
schema = {"timestamp": pl.Int64, "close": pl.Float64}
px = pl.concat([pl.read_csv(hist_path, columns=["timestamp", "close"], schema_overrides=schema).filter(pl.col("timestamp") >= START),
                pl.read_csv(upd_path, columns=["timestamp", "close"], schema_overrides=schema)]).unique("timestamp").sort("timestamp")
close_by_ts = dict(zip(px["timestamp"].to_list(), px["close"].to_list()))
LAST_TS = px["timestamp"].max() + 60


def P(ts):
    return close_by_ts.get(int(ts) - 60, np.nan)


def ksum(x, k):
    o = np.full(n, np.nan)
    for i in range(k - 1, n):
        o[i] = x[i - k + 1:i + 1].sum()
    return o


def sharpe(x, ppy=252):
    x = np.asarray(x, float)
    return x.mean() / x.std(ddof=1) * np.sqrt(ppy) if len(x) > 2 and x.std(ddof=1) > 0 else np.nan


FIRST = int(np.argmax(~np.isnan(sig["flow5_z"].to_numpy())))     # 2024-02-15, common start


def run(pos_full, ret=None, start=FIRST, placebo=True, cost=10.0):
    ret = ret_e1 if ret is None else ret
    pos, rr = pos_full[:-1][start:].astype(float), ret[start:]
    ok = ~np.isnan(pos) & ~np.isnan(rr)
    f, l = int(np.argmax(ok)), len(ok) - int(np.argmax(ok[::-1]))
    pos, rr = pos[f:l], rr[f:l]
    assert not np.isnan(pos).any() and not np.isnan(rr).any()
    pnl = rule_pnl(pos, rr, cost)
    m = rule_metrics(pnl, pos)
    m["p"] = rule_rotation_p(pos, rr, cost)[0] if placebo else np.nan
    return m, pnl, pos


R1 = np.sign(flow)
R3 = np.sign(ksum(flow, 5))

# ------------------------------------------------------------------ A. is each fund's number dated to the day it happened?
say("== A. Dating of the flows: correlation of each fund's flow with the return of day t-1, t, t+1")
say(f"   {'fund':<8}{'t-1':>7}{'t':>7}{'t+1':>7}   share of |flow|")
tot_abs = sum(np.nansum(np.abs(panel[c].to_numpy())) for c in ["IBIT", "FBTC", "BITB", "ARKB", "GBTC", "BTC", "HODL", "BTCO", "EZBC", "BRRR", "BTCW", "MSBT"])
for c in ["IBIT", "FBTC", "ARKB", "GBTC", "BITB", "Total"]:
    x = np.nan_to_num(panel[c].to_numpy(), nan=0.0)
    out = []
    for k in (-1, 0, 1):
        rk = np.roll(r, -k)
        if k == 1:
            rk[-1] = np.nan
        if k == -1:
            rk[0] = np.nan
        ok = ~np.isnan(rk)
        out.append(np.corrcoef(x[ok], rk[ok])[0, 1])
    share = "" if c == "Total" else f"{np.abs(x).sum() / tot_abs:.2f}"
    say(f"   {c:<8}{out[0]:>7.2f}{out[1]:>7.2f}{out[2]:>7.2f}   {share}")
others = flow - np.nan_to_num(ibit, nan=0.0)
x1 = np.column_stack([np.ones(n), r, np.roll(r, 1)])
x1[:2] = np.nan
ok = ~np.isnan(x1).any(axis=1)
for lab, y in (("IBIT", np.nan_to_num(ibit, nan=0.0)), ("other funds", others)):
    b = np.linalg.lstsq(x1[ok], y[ok], rcond=None)[0]
    say(f"   {lab}: US$m per 1% return of the same day {b[1] / 100:+.1f}, of the day before {b[2] / 100:+.1f}")

# ------------------------------------------------------------------ B. IBIT's number late
say()
say("== B. If IBIT's number were not in the table at the entry time (E1 entry, long/short, 10 bps)")
ib = np.nan_to_num(ibit, nan=0.0)
ib_lag = np.concatenate([[0.0], ib[:-1]])
late = others + ib_lag                      # other funds of day t + IBIT of day t-1
for lab, x in (("full table (as reported)", flow), ("IBIT one day stale", late), ("other funds only", others)):
    a, _, _ = run(np.sign(x))
    b, _, _ = run(np.sign(ksum(x, 5)))
    say(f"   {lab:<26} R1 sign: Sharpe {a['sharpe']:.2f} (p {a['p']:.3f})   R3 5-day sum: Sharpe {b['sharpe']:.2f} (p {b['p']:.3f})")
say(f"   sign of the full table equals sign with IBIT stale on {np.mean(np.sign(flow) == np.sign(late)):.0%} of days; "
    f"5-day sums agree on {np.mean(np.sign(ksum(flow, 5))[5:] == np.sign(ksum(late, 5))[5:]):.0%}")

# ------------------------------------------------------------------ C. entry time for the rules
say()
say("== C. Shifting the whole trading clock (entry and exit) by hours from 09:30 ET")
say(f"   {'entry (ET)':<28}{'R1 Sharpe':>10}{'p':>7}{'R3 Sharpe':>11}{'p':>7}")
rowsC = []
for lab, dh in (("20:00 same evening *", -13.5), ("00:00 *", -9.5), ("02:00", -7.5), ("04:00", -5.5), ("09:30 (reported)", 0.0),
                ("11:00", 1.5), ("12:30", 3.0), ("14:00", 4.5), ("16:00", 6.5)):
    pp = np.array([P(t + dh * 3600) for t in tse1])
    rr = pp[1:] / pp[:-1] - 1.0
    a, _, _ = run(R1, rr)
    b, _, _ = run(R3, rr)
    rowsC.append({"entry": lab, "r1": a["sharpe"], "r1_p": a["p"], "r3": b["sharpe"], "r3_p": b["p"]})
    say(f"   {lab:<28}{a['sharpe']:>10.2f}{a['p']:>7.3f}{b['sharpe']:>11.2f}{b['p']:>7.3f}")
say("   * before the last fund's number was posted on the days that could be checked (23:45 to 02:12 ET)")
pl.DataFrame(rowsC).write_csv(f"{out_dir}/review_entry_shift.csv")

# ------------------------------------------------------------------ D. where in time the drift is earned
say()
say("== D. Where the drift is earned: return in the direction of the flow (bps), per leg")
nxt_open = np.array([P(int(datetime.combine(d, time(9, 30), tzinfo=ET).timestamp())) for d in D])      # 09:30 ET on trading day i
legs = {}
legs["cut-off -> 09:30 next calendar day (before entry)"] = np.log(pe1 / p16)
w = np.full(n, np.nan); w[:-1] = np.log(nxt_open[1:] / pe1[:-1]); legs["entry -> 09:30 of the next session (weekend or holiday wait)"] = w
s = np.full(n, np.nan); s[:-1] = np.log(p16[1:] / nxt_open[1:]); legs["next session, 09:30 -> 16:00"] = s
g = np.full(n, np.nan); g[:-1] = np.log(pe1[1:] / p16[1:]); legs["night after, 16:00 -> next entry"] = g
sgn = np.sign(flow)
long_wait = np.zeros(n, bool); long_wait[:-1] = np.diff(tse1) > 30 * 3600
say(f"   {'leg':<62}{'all days':>18}{'24h days':>18}{'Fri/holiday':>18}")
for name, v in legs.items():
    out = f"   {name:<62}"
    for msk in (np.ones(n, bool), ~long_wait, long_wait):
        ok = ~np.isnan(v) & msk & ~np.isnan(fz)
        x = sgn[ok] * v[ok] * 1e4
        t = x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))
        out += f"{x.mean():>9.1f} (t {t:>4.1f})"
    say(out)
say(f"   days: all {int((~np.isnan(fz)).sum())}, 24h {int((~long_wait & ~np.isnan(fz)).sum())}, Fri/holiday {int((long_wait & ~np.isnan(fz)).sum())}")
# inside the next session
say("   inside the next session (all days), return in the direction of the flow:")
cuts = [(9, 30), (11, 0), (12, 30), (14, 0), (16, 0)]
pr = {c: np.array([P(int(datetime.combine(d, time(*c), tzinfo=ET).timestamp())) for d in D]) for c in cuts}
for a, b in zip(cuts[:-1], cuts[1:]):
    v = np.full(n, np.nan); v[:-1] = np.log(pr[b][1:] / pr[a][1:])
    ok = ~np.isnan(v) & ~np.isnan(fz)
    x = sgn[ok] * v[ok] * 1e4
    say(f"     {a[0]:02d}:{a[1]:02d} -> {b[0]:02d}:{b[1]:02d}: {x.mean():>6.1f} bps (t {x.mean() / (x.std(ddof=1) / np.sqrt(len(x))):.1f})")

# ------------------------------------------------------------------ E. R3: first day after a flip against the rest
say()
say("== E. R3: the first period after each change of position against all other periods")
m3, pnl3, pos3 = run(R3, placebo=False)
chg = np.concatenate([[True], pos3[1:] != pos3[:-1]])
say(f"   first period after a change: {int(chg.sum())} periods, PnL {pnl3[chg].sum():.0f} USD ({pnl3[chg].mean():+.1f} a period)")
say(f"   all other periods:           {int((~chg).sum())} periods, PnL {pnl3[~chg].sum():.0f} USD ({pnl3[~chg].mean():+.1f} a period), Sharpe of these alone {sharpe(pnl3[~chg]):.2f}")
gross_first = pnl3[chg].sum() + 1000 * 0.001 * np.abs(np.diff(np.concatenate([[0.0], pos3]))).sum()
say(f"   costs are all charged on first periods ({1000 * 0.001 * np.abs(np.diff(np.concatenate([[0.0], pos3]))).sum():.0f} USD); before costs they made {gross_first:.0f} USD")

# ------------------------------------------------------------------ F. mechanism: is it tomorrow's flow?
say()
say("== F. Mechanism: next-session return (E1 -> 16:00 ET of day t+1) on today's flow, with and without tomorrow's flow")
y = np.full(n, np.nan); y[:-1] = np.log(p16[1:] / pe1[:-1])
fz_next = np.concatenate([fz[1:], [np.nan]])
ok = ~np.isnan(y) & ~np.isnan(fz) & ~np.isnan(fz_next)
s1, t1, nn, r2a = nw_ols(y[ok], fz[ok], 5)
X = np.column_stack([np.ones(ok.sum()), fz[ok], fz_next[ok]])
b = np.linalg.lstsq(X, y[ok], rcond=None)[0]
u = y[ok] - X @ b
xtx = np.linalg.inv(X.T @ X)
xu = X * u[:, None]
S = xu.T @ xu
for l in range(1, 6):
    G = xu[l:].T @ xu[:-l]
    S += (1 - l / 6) * (G + G.T)
tt = b / np.sqrt(np.diag(xtx @ S @ xtx))
say(f"   today's flow alone: {s1 * 100:+.3f}% per sd (t {t1:.2f})")
say(f"   with tomorrow's flow added (not knowable in advance): today's {b[1] * 100:+.3f}% (t {tt[1]:.2f}), tomorrow's {b[2] * 100:+.3f}% (t {tt[2]:.2f})")
say(f"   correlation of flow_z with the next day's flow_z: {np.corrcoef(fz[ok], fz_next[ok])[0, 1]:.2f}")

# ------------------------------------------------------------------ G. is it a few extreme days?
say()
say("== G. Outliers: the one-day test (flow_z -> return from E1 to the next E1) without leaning on extremes")
yv = sig["fwd_e1_h1"].to_numpy()
ok = ~np.isnan(yv) & ~np.isnan(fz)
sp = sst.spearmanr(fz[ok], yv[ok])
say(f"   Spearman rank correlation {sp.statistic:.3f} (p {sp.pvalue:.4f}); Pearson {np.corrcoef(fz[ok], yv[ok])[0, 1]:.3f}")
lo, hi = np.percentile(yv[ok], [1, 99])
s_w, t_w, _, _ = nw_ols(np.clip(yv[ok], lo, hi), fz[ok], 5)
say(f"   returns winsorised at 1% and 99%: slope {s_w * 100:+.3f}% (t {t_w:.2f}); as reported +0.201% (t 2.38)")
hit = np.sign(flow[ok]) == np.sign(yv[ok])
say(f"   the next period moved in the flow's direction on {hit.mean():.1%} of {int(ok.sum())} days (binomial p against 50%: {sst.binomtest(int(hit.sum()), int(ok.sum()), 0.5).pvalue:.4f})")
up_base = (yv[ok] > 0).mean()
say(f"   base rate: {up_base:.1%} of periods were up and {np.mean(flow[ok] > 0):.1%} of flows were positive, so chance agreement is "
    f"{up_base * np.mean(flow[ok] > 0) + (1 - up_base) * (1 - np.mean(flow[ok] > 0)):.1%}")

# ------------------------------------------------------------------ H. price momentum measured as late as the flow rule trades
say()
say("== H. Price-trend rule given the same clock (return measured up to the entry price itself)")
lp = np.log(pe1)
for k in (1, 5, 10, 20):
    mom = np.full(n, np.nan); mom[k:] = np.sign(lp[k:] - lp[:-k])
    a, _, _ = run(mom)
    say(f"   sign of the last {k:>2} periods' return: Sharpe {a['sharpe']:.2f} (p {a['p']:.3f}), trades {a['trades']}")

# ------------------------------------------------------------------ I. a second, different placebo
say()
say("== I. Second placebo: positions cut into 20-day blocks and shuffled (5,000 draws)")
rng = np.random.default_rng(5)
for lab, pf in (("R1 sign", R1), ("R3 5-day sum", R3)):
    m, pnl, pos = run(pf, placebo=False)
    rr = ret_e1[FIRST:][:len(pos)]
    nb = len(pos) // 20
    blocks = [pos[i * 20:(i + 1) * 20] for i in range(nb)] + ([pos[nb * 20:]] if len(pos) % 20 else [])
    draws = []
    for _ in range(5000):
        order = rng.permutation(len(blocks))
        pr_ = np.concatenate([blocks[i] for i in order])
        draws.append(rule_metrics(rule_pnl(pr_, rr, 10.0), pr_)["sharpe"])
    draws = np.array(draws)
    say(f"   {lab:<14} observed {m['sharpe']:.2f}; shuffled blocks: median {np.median(draws):.2f}, 95th pct {np.percentile(draws, 95):.2f}; p {(1 + np.sum(draws >= m['sharpe'])) / 5001:.4f}")

# ------------------------------------------------------------------ J. sizing and marking conventions
say()
say("== J. Same trades, different bookkeeping (R3 and R1, long/short, 10 bps)")


def utc_daily_constant_notional(target, first_i):
    """1,000 USD re-set at every mark (UTC midnight) and at every trade; PnL booked per UTC day."""
    ev = {int(tse1[i]): float(target[i]) for i in range(first_i, n - 1)}
    t0, t_end = int(tse1[first_i]), int(tse1[n - 1])
    mids = []
    d = datetime.fromtimestamp(t0, timezone.utc).replace(hour=0, minute=0, second=0) + timedelta(days=1)
    while int(d.timestamp()) <= t_end:
        mids.append(int(d.timestamp())); d += timedelta(days=1)
    stamps = sorted(set(ev) | set(mids) | {t_end})
    pos, prev_ts, acc, out = 0.0, None, 0.0, []
    for ts in stamps:
        if prev_ts is not None:
            acc += 1000.0 * pos * (P(ts) / P(prev_ts) - 1.0)
        if ts in ev or ts == t_end:
            new = ev.get(ts, 0.0) if ts != t_end else 0.0
            acc -= 1000.0 * 0.001 * abs(new - pos)
            pos = new
        if ts in mids or ts == t_end:
            out.append(acc); acc = 0.0
        prev_ts = ts
    return np.array(out)


for lab, tgt, rep in (("R3 5-day sum", R3, "1.34"), ("R1 sign", R1, "0.93"), ("always long", np.ones(n), "0.40")):
    d1 = utc_daily_constant_notional(tgt, FIRST)
    say(f"   {lab:<14} constant 1,000 USD, booked per UTC day, x sqrt(365): Sharpe {sharpe(d1, 365):.2f}, total {d1.sum():.0f} USD | report (trading-day periods, x sqrt(252)): {rep}")
say("   (fixed BTC quantity per spell, per UTC day, from part 1: R3 1.20, R1 0.83, a real buy-and-hold of 1,000 USD 0.07)")
bh_tot = 1000 * (pe1[-1] / pe1[FIRST] - 1)
say(f"   a real buy-and-hold of 1,000 USD from the first R3 entry to the last: {bh_tot:+.0f} USD in total ({pe1[FIRST]:,.0f} -> {pe1[-1]:,.0f}); "
    f"the 'always long, re-set daily' line earns {1000 * ret_e1[FIRST:].sum():.0f} USD because it sells into rises and buys into falls every day")
open(f"{out_dir}/review_stress.txt", "w").write("\n".join(lines) + "\n")
