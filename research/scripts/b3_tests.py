"""Correlation structure, pre-registered regressions, latency ladder, splits.

usage: b3_tests.py SIGNALS_PARQUET RESULTS_DIR
"""
import sys
from datetime import date

import numpy as np
import polars as pl
from scipy import stats as sst

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from stats import bh, nw_ols, rotation_p  # noqa: E402

sig_path, out_dir = sys.argv[1:3]
df = pl.read_parquet(sig_path).sort("Date")
n = df.height
D = df["Date"].to_list()
flow = df["flow"].to_numpy()
r = df["r_day"].to_numpy()
p16 = df["p16"].to_numpy()
lines = []


def say(s=""):
    print(s)
    lines.append(s)


# ---------------------------------------------------------------- 1. correlation structure
say("== 1. Correlation of day-t total flow with the 16:00-to-16:00 ET return of day t+k")
say(f"{'k':>4} {'pearson':>8} {'spearman':>9} {'n':>5}")
corr_rows = []
for k in range(-5, 6):
    rk = np.roll(r, -k)
    if k > 0:
        rk[n - k:] = np.nan
    elif k < 0:
        rk[:-k] = np.nan
    ok = ~np.isnan(rk)
    pe = np.corrcoef(flow[ok], rk[ok])[0, 1]
    sp = sst.spearmanr(flow[ok], rk[ok]).statistic
    corr_rows.append({"k": k, "pearson": pe, "spearman": sp, "n": int(ok.sum())})
    say(f"{k:>4} {pe:>8.3f} {sp:>9.3f} {int(ok.sum()):>5}")
pl.DataFrame(corr_rows).write_csv(f"{out_dir}/leadlag_corr.csv")
prior5 = np.full(n, np.nan)
next5 = np.full(n, np.nan)
prior5[6:] = np.log(p16[5:n - 1] / p16[:n - 6])        # 16:00 t-6 -> 16:00 t-1
next5[:n - 5] = np.log(p16[5:] / p16[:n - 5])          # 16:00 t -> 16:00 t+5
for name, v in (("prior 5 sessions (t-5..t-1)", prior5), ("next 5 sessions (t+1..t+5)", next5)):
    ok = ~np.isnan(v)
    say(f"flow vs return of the {name}: pearson {np.corrcoef(flow[ok], v[ok])[0, 1]:.3f}, "
        f"spearman {sst.spearmanr(flow[ok], v[ok]).statistic:.3f}, n {int(ok.sum())}")
# the same-day number by sub-period
for lab, lo, hi in (("2024", date(2024, 1, 1), date(2024, 12, 31)), ("2025", date(2025, 1, 1), date(2025, 12, 31)),
                    ("2026", date(2026, 1, 1), date(2026, 12, 31))):
    m = np.array([(lo <= d <= hi) for d in D]) & ~np.isnan(r)
    r1 = np.roll(r, -1); r1[-1] = np.nan
    m1 = m & ~np.isnan(r1)
    rm1 = np.roll(r, 1); rm1[0] = np.nan
    m0 = m & ~np.isnan(rm1)
    say(f"  {lab}: same day {np.corrcoef(flow[m], r[m])[0, 1]:.3f}, previous day {np.corrcoef(flow[m0], rm1[m0])[0, 1]:.3f}, "
        f"next day {np.corrcoef(flow[m1], r1[m1])[0, 1]:.3f} (n {int(m.sum())})")

# flows explained by returns (price leads flow)
say()
say("== 2. Flow regressed on returns (US$m per 1% return, Newey-West 5 lags)")
Xc = [np.ones(n)] + [np.roll(r, k) for k in range(0, 4)]
for k in range(0, 4):
    Xc[1 + k][:k + 1] = np.nan
X = np.column_stack(Xc)
ok = ~np.isnan(X).any(axis=1)
Xo, yo = X[ok], flow[ok]
xtx_inv = np.linalg.inv(Xo.T @ Xo)
beta = xtx_inv @ Xo.T @ yo
u = yo - Xo @ beta
xu = Xo * u[:, None]
S = xu.T @ xu
for l in range(1, 6):
    G = xu[l:].T @ xu[:-l]
    S += (1 - l / 6) * (G + G.T)
V = xtx_inv @ S @ xtx_inv
r2 = 1 - (u @ u) / ((yo - yo.mean()) @ (yo - yo.mean()))
for k in range(0, 4):
    say(f"  return of day t-{k}: {beta[1 + k] / 100:+.1f} US$m per 1%  (t {beta[1 + k] / np.sqrt(V[1 + k, 1 + k]):.2f})")
say(f"  R2 {r2:.3f}, n {int(ok.sum())}")
only_lag = np.column_stack([np.ones(n), np.roll(r, 1), np.roll(r, 2), np.roll(r, 3)])
only_lag[:4] = np.nan
ok2 = ~np.isnan(only_lag).any(axis=1)
b2 = np.linalg.lstsq(only_lag[ok2], flow[ok2], rcond=None)[0]
u2 = flow[ok2] - only_lag[ok2] @ b2
say(f"  R2 from past returns only (t-1..t-3): {1 - (u2 @ u2) / ((flow[ok2] - flow[ok2].mean()) @ (flow[ok2] - flow[ok2].mean())):.3f}")

# ---------------------------------------------------------------- 3. pre-registered families
SIGNALS = ["flow_z", "flow_sign", "resid_z", "flow5_z"]
HORIZONS = [1, 5, 10]
CASH_END = date(2025, 7, 28)
is_cash = np.array([d <= CASH_END for d in D])
is_trans = (df["source"] == "transcribed_2026-11-29").to_numpy()
yr = np.array([d.year for d in D])


def one(sig, fwd, h, mask=None, placebo=True):
    x = df[sig].to_numpy()
    y = df[fwd].to_numpy()
    ok = ~np.isnan(x) & ~np.isnan(y)
    if mask is not None:
        ok &= mask
    lags = max(5, 2 * h)
    slope, t, nn, r2 = nw_ols(y[ok], x[ok], lags)
    p = rotation_p(y[ok], x[ok], lags)[0] if placebo else np.nan
    return slope, t, nn, r2, p


rows = []
for fam, entry in (("primary_E1", "e1"), ("secondary_E0", "e0")):
    for sig in SIGNALS:
        for h in HORIZONS:
            slope, t, nn, r2, p = one(sig, f"fwd_{entry}_h{h}", h)
            row = {"family": fam, "signal": sig, "h": h, "slope_pct": slope * 100, "t": t, "n": nn, "r2": r2, "placebo_p": p}
            for lab, m in (("cash", is_cash), ("inkind", ~is_cash), ("y2024", yr == 2024), ("y2025", yr == 2025),
                           ("y2026", yr == 2026), ("ex_transcribed", ~is_trans)):
                s2, t2, n2, _, _ = one(sig, f"fwd_{entry}_h{h}", h, mask=m, placebo=False)
                row[f"t_{lab}"] = t2
                row[f"n_{lab}"] = n2
            rows.append(row)
res = pl.DataFrame(rows)
qs = []
for fam in ("primary_E1", "secondary_E0"):
    sub = res.filter(pl.col("family") == fam)
    qs.extend(bh(sub["placebo_p"].to_numpy()).tolist())
res = res.with_columns(pl.Series("bh_q", qs))
res.write_csv(f"{out_dir}/tests.csv")
for fam in ("primary_E1", "secondary_E0"):
    sub = res.filter(pl.col("family") == fam)
    say()
    say(f"== 3. {fam}: forward return (%) per unit of signal")
    say(f"{'signal':<10}{'h':>3}{'slope%':>8}{'t':>7}{'p_plac':>8}{'q':>7}{'n':>5} |{'t cash':>7}{'t inkind':>9}{'t 2024':>7}{'t 2025':>7}{'t 2026':>7}{'t exTr':>7}")
    for rw in sub.to_dicts():
        say(f"{rw['signal']:<10}{rw['h']:>3}{rw['slope_pct']:>8.3f}{rw['t']:>7.2f}{rw['placebo_p']:>8.3f}{rw['bh_q']:>7.3f}{rw['n']:>5} |"
            f"{rw['t_cash']:>7.2f}{rw['t_inkind']:>9.2f}{rw['t_y2024']:>7.2f}{rw['t_y2025']:>7.2f}{rw['t_y2026']:>7.2f}{rw['t_ex_transcribed']:>7.2f}")
    say(f"   nominal placebo p < 0.05: {sub.filter(pl.col('placebo_p') < 0.05).height} of {sub.height}; "
        f"of those in the copy direction: {sub.filter((pl.col('placebo_p') < 0.05) & (pl.col('t') > 0)).height}; "
        f"BH survivors at 10%: {sub.filter(pl.col('bh_q') < 0.10).height}; slopes in the copy direction: {sub.filter(pl.col('t') > 0).height}")

# ---------------------------------------------------------------- 4. latency ladder
say()
say("== 4. Latency ladder: return from the entry time to 16:00 ET of day t+1, per unit of signal")
say(f"{'entry':<22}" + "".join(f"{s + ' slope%':>16}{'t':>7}" for s in ("flow_z", "resid_z")))
lad_rows = []
for lab, col in [(f"16:00 ET + {k}h", f"lad_{k}h") for k in (0, 2, 4, 6, 8, 10, 12)] + [("09:30 ET next day (E1)", "lad_e1")]:
    out = f"{lab:<22}"
    rec = {"entry": lab}
    for s in ("flow_z", "resid_z"):
        slope, t, nn, r2, _ = one(s, col, 1, placebo=False)
        out += f"{slope * 100:>16.3f}{t:>7.2f}"
        rec[f"{s}_slope_pct"] = slope * 100
        rec[f"{s}_t"] = t
    lad_rows.append(rec)
    say(out)
pl.DataFrame(lad_rows).write_csv(f"{out_dir}/latency_ladder.csv")
say("  the piece before the tradeable entry (16:00 ET day t -> E1):")
for s in ("flow_z", "resid_z"):
    slope, t, nn, r2, _ = one(s, "gap_16_to_e1", 1, placebo=False)
    say(f"    {s}: slope {slope * 100:+.3f}% per unit, t {t:.2f}, n {nn}")

# ---------------------------------------------------------------- 5. what the tests could see
say()
nn = int(np.sum(~np.isnan(df["flow_z"].to_numpy()) & ~np.isnan(df["fwd_e1_h1"].to_numpy())))
rho = 2.8 / np.sqrt(nn)
say(f"== 5. Power: n {nn}; smallest daily correlation detectable with 80% power at nominal 5%: {rho:.3f}, "
    f"about a Sharpe of {rho * np.sqrt(252):.2f} for a linear timing rule. A Sharpe-1 edge (correlation {1 / np.sqrt(252):.3f}) "
    f"would be detected with probability {sst.norm.cdf(np.sqrt(nn) / np.sqrt(252) - 1.96):.2f}.")
open(f"{out_dir}/tests_summary.txt", "w").write("\n".join(lines) + "\n")
