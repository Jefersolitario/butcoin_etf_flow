"""(a) Is the rotation placebo calibrated on this sample?  (b) How good is the best of the four primary rules by chance?
Post hoc.

usage: c3_placebo_checks.py SIGNALS_PARQUET RESULTS_DIR
"""
import sys

import numpy as np
import polars as pl

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from stats import nw_ols, rule_metrics, rule_pnl  # noqa: E402

sig_path, out_dir = sys.argv[1:3]
df = pl.read_parquet(sig_path).sort("Date")
n = df.height
lines = []


def say(s=""):
    print(s)
    lines.append(s)


# (a) calibration: real next-day returns, simulated signal with the flow's persistence (AR(1), 0.54), no link
y_all = df["fwd_e1_h1"].to_numpy()
y = y_all[~np.isnan(y_all)][20:]
N = len(y)
rng = np.random.default_rng(11)


def ar1(rho, size):
    e = rng.standard_normal(size)
    x = np.empty(size)
    x[0] = e[0]
    for i in range(1, size):
        x[i] = rho * x[i - 1] + np.sqrt(1 - rho ** 2) * e[i]
    return x


def rot_p(yv, xv, lags=5, min_shift=20):
    t_obs = nw_ols(yv, xv, lags)[1]
    ts = np.array([nw_ols(yv, np.roll(xv, s), lags)[1] for s in range(min_shift, len(yv) - min_shift + 1, 3)])
    return (1 + np.sum(np.abs(ts) >= abs(t_obs))) / (1 + len(ts))


SIMS = 300
rej0 = np.mean([rot_p(y, ar1(0.54, N)) < 0.05 for _ in range(SIMS)])
sd_y = y.std()
planted = []
for _ in range(SIMS):
    x = ar1(0.54, N)
    yy = rng.permutation(y) + 0.002 * x          # planted: +0.20% per unit, the size estimated for flow_z
    planted.append(rot_p(yy, x) < 0.05)
say(f"(a) rotation placebo on {N} days, {SIMS} simulations: rejects a true null {rej0:.3f} of the time at nominal 0.05; "
    f"finds a planted +0.20% per unit effect {np.mean(planted):.2f} of the time")

# (b) best of the four primary long/short rules under a common rotation
fz = df["flow_z"].to_numpy()
start = int(np.argmax(~np.isnan(df["flow5_z"].to_numpy())))
big = np.zeros(n)
last_dir, last_i = 0.0, -10 ** 9
for i in range(n):
    if not np.isnan(fz[i]) and abs(fz[i]) > 1:
        last_dir, last_i = np.sign(fz[i]), i
    big[i] = last_dir if i - last_i < 5 else 0.0
POS = {"R1": df["flow_sign"].to_numpy(), "R2": np.nan_to_num(np.sign(df["resid"].to_numpy()), nan=0.0),
       "R3": np.sign(df["flow5_z"].to_numpy()), "R4": big}
pe1 = df["p_e1"].to_numpy()
ret = (pe1[1:] / pe1[:-1] - 1.0)[start:]
P = {k: v[:-1][start:] for k, v in POS.items()}


def sharpe(pos):
    return rule_metrics(rule_pnl(pos, ret, 10.0), pos)["sharpe"]


obs = {k: sharpe(v) for k, v in P.items()}
best_obs = max(obs.values())
M = len(ret)
best = np.array([max(sharpe(np.roll(v, s)) for v in P.values()) for s in range(20, M - 20 + 1)])
say(f"(b) observed Sharpe on the common grid: " + ", ".join(f"{k} {v:.2f}" for k, v in obs.items()))
say(f"    best of the four under a common rotation: median {np.median(best):.2f}, 95th pct {np.percentile(best, 95):.2f}; "
    f"share of rotations whose best rule reaches {best_obs:.2f} or more: {(1 + np.sum(best >= best_obs)) / (1 + len(best)):.3f}")
# the eight flow-sum windows of diagnostics A, as a family
flow = df["flow"].to_numpy()


def ksum(x, k):
    o = np.full(n, np.nan)
    for i in range(k - 1, n):
        o[i] = x[i - k + 1:i + 1].sum()
    return o


W = {k: np.sign(ksum(flow, k))[:-1][start:] for k in (1, 2, 3, 5, 7, 10, 15, 20)}
obs_w = {k: sharpe(v) for k, v in W.items()}
med_obs = float(np.median(list(obs_w.values())))
med = np.array([np.median([sharpe(np.roll(v, s)) for v in W.values()]) for s in range(20, M - 20 + 1)])
say(f"    eight flow-sum windows (1 to 20 days): median Sharpe {med_obs:.2f}, mean {np.mean(list(obs_w.values())):.2f}; "
    f"share of rotations with a median at least that high: {(1 + np.sum(med >= med_obs)) / (1 + len(med)):.3f}")
open(f"{out_dir}/placebo_checks.txt", "w").write("\n".join(lines) + "\n")
