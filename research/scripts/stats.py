"""Shared statistics: Newey-West OLS, rotation placebo, Benjamini-Hochberg, rule metrics."""
import numpy as np


def nw_ols(y: np.ndarray, x: np.ndarray, lags: int):
    """OLS of y on [1, x] with Newey-West (Bartlett) errors, no small-sample correction.
    Returns slope, t of the slope, n, R2."""
    y = np.asarray(y, float)
    X = np.column_stack([np.ones(len(y)), np.asarray(x, float)])
    n, k = X.shape
    xtx_inv = np.linalg.inv(X.T @ X)
    beta = xtx_inv @ X.T @ y
    u = y - X @ beta
    xu = X * u[:, None]
    S = xu.T @ xu
    for l in range(1, lags + 1):
        w = 1.0 - l / (lags + 1.0)
        G = xu[l:].T @ xu[:-l]
        S += w * (G + G.T)
    V = xtx_inv @ S @ xtx_inv
    r2 = 1.0 - (u @ u) / ((y - y.mean()) @ (y - y.mean()))
    j = k - 1
    return beta[j], beta[j] / np.sqrt(V[j, j]), n, r2


def rotation_p(y: np.ndarray, x: np.ndarray, lags: int, min_shift: int = 20):
    """Two-sided placebo p: rotate x against y by every shift in [min_shift, n-min_shift]."""
    _, t_obs, n, _ = nw_ols(y, x, lags)
    shifts = range(min_shift, n - min_shift + 1)
    ts = np.array([nw_ols(y, np.roll(x, s), lags)[1] for s in shifts])
    p = (1 + np.sum(np.abs(ts) >= abs(t_obs))) / (1 + len(ts))
    return p, ts


def bh(pvals, q=0.10):
    """Benjamini-Hochberg: returns q-values (adjusted p) in the input order."""
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p)
    adj = np.empty(n)
    prev = 1.0
    for rank, idx in enumerate(order[::-1]):
        i = n - rank
        prev = min(prev, p[idx] * n / i)
        adj[idx] = prev
    return adj


def rule_pnl(pos: np.ndarray, ret: np.ndarray, cost_bps: float, notional: float = 1000.0):
    """Per-period PnL in USD. pos[i] is held over period i (simple return ret[i]);
    cost is charged on every change of position, including the first entry."""
    pos = np.asarray(pos, float)
    prev = np.concatenate([[0.0], pos[:-1]])
    cost = np.abs(pos - prev) * cost_bps / 1e4
    return notional * (pos * ret - cost)


def rule_metrics(pnl: np.ndarray, pos: np.ndarray, notional: float = 1000.0, periods_per_year: float = 252.0):
    r = pnl / notional
    sd = r.std(ddof=1)
    sharpe = np.nan if sd == 0 else r.mean() / sd * np.sqrt(periods_per_year)
    eq = np.cumsum(pnl)
    dd = (eq - np.maximum.accumulate(np.concatenate([[0.0], eq]))[1:]).min()
    prev = np.concatenate([[0.0], pos[:-1]])
    return {"sharpe": sharpe, "ann_ret": r.mean() * periods_per_year, "total_usd": eq[-1], "max_dd_usd": dd,
            "trades": int(np.sum(pos != prev)), "in_market": float(np.mean(pos != 0)), "n": len(pnl)}


def rule_rotation_p(pos: np.ndarray, ret: np.ndarray, cost_bps: float, min_shift: int = 20):
    """One-sided placebo p for the Sharpe: rotate the position series against returns."""
    obs = rule_metrics(rule_pnl(pos, ret, cost_bps), pos)["sharpe"]
    n = len(pos)
    sh = []
    for s in range(min_shift, n - min_shift + 1):
        pr = np.roll(pos, s)
        sh.append(rule_metrics(rule_pnl(pr, ret, cost_bps), pr)["sharpe"])
    sh = np.array(sh)
    return (1 + np.sum(sh >= obs)) / (1 + len(sh)), sh
