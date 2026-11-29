"""Signals and forward returns. Everything here is causal as of the completed table of day t.

usage: b2_signals.py PANEL_PARQUET OUT_PARQUET
"""
import sys

import numpy as np
import polars as pl

panel_path, out_path = sys.argv[1:3]
df = pl.read_parquet(panel_path).sort("Date")
n = df.height
flow = df["Total"].to_numpy()
p16 = df["p16"].to_numpy()
pe1 = df["p_e1"].to_numpy()

r_day = np.full(n, np.nan)
r_day[1:] = np.log(p16[1:] / p16[:-1])          # 16:00 ET t-1 -> 16:00 ET t


def trailing_sd(x: np.ndarray, win: int = 60, min_obs: int = 20) -> np.ndarray:
    out = np.full(len(x), np.nan)
    for i in range(len(x)):
        w = x[max(0, i - win):i]
        w = w[~np.isnan(w)]
        if len(w) >= min_obs:
            out[i] = w.std(ddof=1)
    return out


sd60 = trailing_sd(flow)
flow_z = flow / sd60
flow_sign = np.sign(flow)
flow_sign[np.isnan(sd60)] = np.nan            # same start as flow_z, so all signals share a sample start rule

flow5 = np.full(n, np.nan)
for i in range(4, n):
    flow5[i] = flow[i - 4:i + 1].sum()
flow5_z = flow5 / trailing_sd(flow5)

# residual flow: expanding OLS on [1, r_t, r_t-1..3, F_t-1..3], fitted on days before t, min 120 obs
P, MIN_OBS = 3, 120
cols = [np.ones(n)] + [np.roll(r_day, k) for k in range(0, P + 1)] + [np.roll(flow, k) for k in range(1, P + 1)]
for k in range(0, P + 1):
    cols[1 + k][:k] = np.nan
for k in range(1, P + 1):
    cols[1 + P + k][:k] = np.nan
X = np.column_stack(cols)
ok = ~np.isnan(X).any(axis=1)
idx = np.where(ok)[0]
resid = np.full(n, np.nan)
for j in range(MIN_OBS, len(idx)):
    tr = idx[:j]
    beta, *_ = np.linalg.lstsq(X[tr], flow[tr], rcond=None)
    resid[idx[j]] = flow[idx[j]] - X[idx[j]] @ beta
resid_z = resid / sd60
oos_r2 = 1 - np.nanvar(resid) / np.var(flow[~np.isnan(resid)])
print(f"residual flow: {np.sum(~np.isnan(resid))} days, first {df['Date'][int(np.where(~np.isnan(resid))[0][0])]}, "
      f"out-of-sample R2 of the flow model {oos_r2:.3f}")

out = {"Date": df["Date"], "flow": flow, "ibit": df["IBIT"].to_numpy(), "source": df["source"],
       "p16": p16, "p_e1": pe1, "r_day": r_day,
       "flow_z": flow_z, "flow_sign": flow_sign, "resid": resid, "resid_z": resid_z, "flow5": flow5, "flow5_z": flow5_z}
for h in (1, 5, 10):
    f1 = np.full(n, np.nan)
    f0 = np.full(n, np.nan)
    f1[:n - h] = np.log(pe1[h:] / pe1[:n - h])     # E1(t) -> E1(t+h)
    f0[:n - h] = np.log(p16[h:] / p16[:n - h])     # 16:00 ET t -> 16:00 ET t+h
    out[f"fwd_e1_h{h}"] = f1
    out[f"fwd_e0_h{h}"] = f0
# latency ladder: entry at 16:00 ET + k hours (and at E1), exit 16:00 ET on day t+1
for k in (0, 2, 4, 6, 8, 10, 12):
    pk = df[f"p16_plus{k}h"].to_numpy()
    v = np.full(n, np.nan)
    v[:n - 1] = np.log(p16[1:] / pk[:n - 1])
    out[f"lad_{k}h"] = v
v = np.full(n, np.nan)
v[:n - 1] = np.log(p16[1:] / pe1[:n - 1])
out["lad_e1"] = v
# the piece between the cut-off and the tradeable entry
out["gap_16_to_e1"] = np.log(pe1 / p16)
res = pl.DataFrame(out)
res.write_parquet(out_path)
print("signals written:", out_path, res.height)
print("first valid day per signal:", {c: str(res.filter(pl.col(c).is_not_nan())["Date"].min())
                                      for c in ("flow_z", "flow_sign", "resid_z", "flow5_z")})
print("valid days per signal:", {c: res.filter(pl.col(c).is_not_nan()).height
                                 for c in ("flow_z", "flow_sign", "resid_z", "flow5_z")})
