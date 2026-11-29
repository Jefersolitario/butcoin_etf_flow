"""Post-hoc diagnostics. Nothing here is a pre-registered test; it explains the results.

usage: c1_diagnostics.py SIGNALS_PARQUET RESULTS_DIR
"""
import sys
from datetime import date

import numpy as np
import polars as pl

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from stats import nw_ols, rule_metrics, rule_pnl, rule_rotation_p  # noqa: E402

sig_path, out_dir = sys.argv[1:3]
df = pl.read_parquet(sig_path).sort("Date")
n = df.height
D = np.array(df["Date"].to_list())
flow = df["flow"].to_numpy()
r = df["r_day"].to_numpy()
p16 = df["p16"].to_numpy()
pe1 = df["p_e1"].to_numpy()
ret_e1 = pe1[1:] / pe1[:-1] - 1.0
lines = []


def say(s=""):
    print(s)
    lines.append(s)


def sharpe(x):
    return x.mean() / x.std(ddof=1) * np.sqrt(252) if len(x) > 2 and x.std(ddof=1) > 0 else np.nan


def run(pos_full, start, cost=10.0, placebo=True, lag=0):
    """pos_full[i] = position decided from day i's information, held over E1 period i+lag."""
    pos = pos_full[:-1].copy()
    if lag:
        pos = np.concatenate([np.full(lag, np.nan), pos[:-lag]])
    pos, rr, dd = pos[start:], ret_e1[start:], D[:-1][start:]
    ok = ~np.isnan(pos)
    f = int(np.argmax(ok))
    pos, rr, dd = pos[f:], rr[f:], dd[f:]
    pnl = rule_pnl(pos, rr, cost)
    m = rule_metrics(pnl, pos)
    m["placebo_p"] = rule_rotation_p(pos, rr, cost)[0] if placebo else np.nan
    return m, pnl, pos, dd


def ksum(x, k):
    out = np.full(n, np.nan)
    for i in range(k - 1, n):
        out[i] = x[i - k + 1:i + 1].sum()
    return out


START = int(np.argmax(~np.isnan(df["flow5_z"].to_numpy())))   # common start for like-for-like comparisons
say(f"common start for all rules below: {D[START]}  (E1 entry, long/short, 10 bps a side)")

# ---------------------------------------------------------------- A. flow-trend window and price momentum
say()
say("== A. Sign of the k-day flow sum against sign of the k-day price return, same grid, same costs")
say(f"{'k':>3} | {'FLOW Sharpe':>11}{'p':>7}{'trades':>7} | {'PRICE Sharpe':>12}{'p':>7}{'trades':>7} | {'agree':>6}")
rows = []
lr = np.where(np.isnan(r), 0.0, r)
for k in (1, 2, 3, 5, 7, 10, 15, 20):
    fpos = np.sign(ksum(flow, k))
    mpos = np.sign(ksum(lr, k))
    mpos[:k] = np.nan
    mf, pf, posf, _ = run(fpos, START)
    mm, pm, posm, _ = run(mpos, START)
    agree = float(np.mean(posf == posm))
    rows.append({"k": k, "flow_sharpe": mf["sharpe"], "flow_p": mf["placebo_p"], "flow_trades": mf["trades"],
                 "price_sharpe": mm["sharpe"], "price_p": mm["placebo_p"], "price_trades": mm["trades"], "agree": agree})
    say(f"{k:>3} | {mf['sharpe']:>11.2f}{mf['placebo_p']:>7.3f}{mf['trades']:>7} | {mm['sharpe']:>12.2f}{mm['placebo_p']:>7.3f}{mm['trades']:>7} | {agree:>6.2f}")
pl.DataFrame(rows).write_csv(f"{out_dir}/diag_window_and_momentum.csv")

# ---------------------------------------------------------------- B. does flow add to price momentum?
say()
say("== B. Next-day return (E1 to E1) on the flow signal with price controls (Newey-West 5 lags)")
y = df["fwd_e1_h1"].to_numpy()
r5 = ksum(lr, 5); r5[:5] = np.nan
r1 = r.copy()
for sig in ("flow_z", "flow5_z", "resid_z"):
    x = df[sig].to_numpy()
    for lab, ctr in (("no controls", []), ("+ return of day t", [r1]), ("+ return of day t and 5-day return", [r1, r5])):
        cols = [x] + ctr
        ok = ~np.isnan(y) & ~np.isnan(np.column_stack(cols)).any(axis=1)
        X = np.column_stack([np.ones(ok.sum())] + [c[ok] for c in cols])
        yy = y[ok]
        xtx_inv = np.linalg.inv(X.T @ X)
        b = xtx_inv @ X.T @ yy
        u = yy - X @ b
        xu = X * u[:, None]
        S = xu.T @ xu
        for l in range(1, 6):
            G = xu[l:].T @ xu[:-l]
            S += (1 - l / 6) * (G + G.T)
        V = xtx_inv @ S @ xtx_inv
        ts = b / np.sqrt(np.diag(V))
        extra = "".join(f"  ctrl{j} t {ts[1 + j]:+.2f}" for j in range(1, len(cols)))
        say(f"  {sig:<8} {lab:<36} slope {b[1] * 100:+.3f}%  t {ts[1]:+.2f}  n {int(ok.sum())}{extra}")
# price-only regressions for reference
for lab, x in (("return of day t alone", r1), ("5-day return alone", r5)):
    ok = ~np.isnan(y) & ~np.isnan(x) & ~np.isnan(df["flow5_z"].to_numpy())
    s, t, nn, r2 = nw_ols(y[ok], x[ok], 5)
    say(f"  {lab:<45} slope {s:+.4f} per 1.0 log return, t {t:+.2f}, n {nn}")

# ---------------------------------------------------------------- C. when flow trend and price trend disagree
say()
say("== C. R3 (5-day flow sum) split by whether the 5-day price return has the same sign")
f5 = np.sign(ksum(flow, 5))
m5 = np.sign(r5)
m3, pnl3, pos3, dd3 = run(f5, START)
m5s = m5[:-1][START:][-len(pos3):]
for lab, msk in (("flow and price agree", pos3 == m5s), ("flow and price disagree", pos3 != m5s)):
    x = pnl3[msk]
    say(f"  {lab:<26} days {int(msk.sum()):>4}  PnL {x.sum():>7.0f} USD  mean {x.mean():>6.2f} USD/day  Sharpe {sharpe(x):>5.2f}")
mm, pm, posm, _ = run(m5, START, placebo=False)
x = pm[-len(pos3):][pos3 != m5s]
say(f"  on the disagreement days the price rule made {x.sum():.0f} USD (flow rule: {pnl3[pos3 != m5s].sum():.0f})")

# ---------------------------------------------------------------- D. concentration of R3
say()
say("== D. R3 concentration")
q = np.array([f"{d.year}Q{(d.month - 1) // 3 + 1}" for d in dd3])
say("  PnL by quarter (USD on 1,000): " + ", ".join(f"{k} {pnl3[q == k].sum():+.0f}" for k in sorted(set(q))))
order = np.argsort(pnl3)[::-1]
say(f"  total {pnl3.sum():.0f} USD over {len(pnl3)} days; best 5 days {pnl3[order[:5]].sum():.0f}, best 10 days {pnl3[order[:10]].sum():.0f}")
for drop in (5, 10, 20):
    keep = np.ones(len(pnl3), bool); keep[order[:drop]] = False
    say(f"  Sharpe without the best {drop} days: {sharpe(pnl3[keep]):.2f}")
loo = {k: sharpe(pnl3[q != k]) for k in sorted(set(q))}
worst = min(loo, key=loo.get)
say(f"  leave-one-quarter-out Sharpe: min {loo[worst]:.2f} (without {worst}), max {max(loo.values()):.2f}")
# trades
chg = np.concatenate([[True], pos3[1:] != pos3[:-1]])
starts = np.where(chg)[0]
ends = np.concatenate([starts[1:], [len(pos3)]])
tp = np.array([pnl3[a:b].sum() for a, b in zip(starts, ends)])
say(f"  holding spells: {len(tp)}, winners {int((tp > 0).sum())} ({(tp > 0).mean():.0%}), median length {int(np.median(ends - starts))} days, "
    f"best 5 spells {np.sort(tp)[::-1][:5].sum():.0f} USD of {tp.sum():.0f}")
# block bootstrap CI of the Sharpe (circular blocks of 20 days)
rng = np.random.default_rng(7)
B, L, N = 5000, 20, len(pnl3)
bs = np.empty(B)
for b in range(B):
    st = rng.integers(0, N, size=N // L + 1)
    idx = (st[:, None] + np.arange(L)[None, :]).ravel()[:N] % N
    bs[b] = sharpe(pnl3[idx])
say(f"  block-bootstrap 90% interval for the Sharpe: {np.percentile(bs, 5):.2f} to {np.percentile(bs, 95):.2f}; share below 0: {(bs < 0).mean():.3f}; share below 1: {(bs < 1).mean():.3f}")
bh_m, bh_pnl, _, _ = run(np.ones(n), START, placebo=False)
diff = pnl3 - bh_pnl[-len(pnl3):]
say(f"  buy-and-hold same days: Sharpe {bh_m['sharpe']:.2f}; rule minus buy-and-hold: mean {diff.mean():.2f} USD/day, Sharpe of the difference {sharpe(diff):.2f}")

# ---------------------------------------------------------------- E. later entry (if the table is not complete by 09:30 ET)
say()
say("== E. Entering one trading day later than E1 (table late or revised)")
POS = {"R1 sign": np.sign(flow), "R2 resid": np.sign(df["resid"].to_numpy()), "R3 trend5": f5}
for name, pf in POS.items():
    st = START if name != "R2 resid" else int(np.argmax(~np.isnan(df["resid"].to_numpy())))
    a, _, _, _ = run(pf, st, placebo=False)
    b, _, _, _ = run(pf, st, lag=1)
    say(f"  {name:<10} at E1: Sharpe {a['sharpe']:.2f} | one day later: Sharpe {b['sharpe']:.2f}, placebo p {b['placebo_p']:.3f}")

# ---------------------------------------------------------------- F. inflow days against outflow days
say()
say("== F. Next-day return (E1 to E1) after inflow and outflow days")
yv = df["fwd_e1_h1"].to_numpy()
ok = ~np.isnan(yv)
for lab, msk in (("inflow day", flow > 0), ("outflow day", flow < 0), ("all days", np.ones(n, bool))):
    v = yv[ok & msk]
    say(f"  {lab:<12} n {len(v):>4}  mean {v.mean() * 100:+.3f}%  median {np.median(v) * 100:+.3f}%  share up {(v > 0).mean():.3f}")
fz = df["flow_z"].to_numpy()
for lab, msk in (("flow_z > +1", fz > 1), ("flow_z < -1", fz < -1)):
    v = yv[ok & msk]
    v5 = df["fwd_e1_h5"].to_numpy()[~np.isnan(df["fwd_e1_h5"].to_numpy()) & msk]
    say(f"  {lab:<12} n {len(v):>4}  next day {v.mean() * 100:+.3f}%  next 5 days {v5.mean() * 100:+.3f}%")

# ---------------------------------------------------------------- G. IBIT alone and the rest
say()
say("== G. Sign rule on IBIT alone and on the other funds (E1)")
ibit = df["ibit"].to_numpy()
for name, sgn in (("IBIT flow sign", np.sign(ibit)), ("other funds' flow sign", np.sign(flow - ibit)),
                  ("IBIT 5-day sum", np.sign(ksum(ibit, 5))), ("others 5-day sum", np.sign(ksum(flow - ibit, 5)))):
    m, _, _, _ = run(sgn, START)
    say(f"  {name:<24} Sharpe {m['sharpe']:.2f}  placebo p {m['placebo_p']:.3f}  trades {m['trades']}")
open(f"{out_dir}/diagnostics.txt", "w").write("\n".join(lines) + "\n")
