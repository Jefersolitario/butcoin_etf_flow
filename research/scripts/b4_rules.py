"""Pre-registered copy rules on the tradeable grid (E1) and on the not-tradeable ceiling (E0).

usage: b4_rules.py SIGNALS_PARQUET RESULTS_DIR
"""
import sys
from datetime import date

import numpy as np
import polars as pl

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from stats import rule_metrics, rule_pnl, rule_rotation_p  # noqa: E402

sig_path, out_dir = sys.argv[1:3]
df = pl.read_parquet(sig_path).sort("Date")
n = df.height
D = df["Date"].to_list()
lines = []


def say(s=""):
    print(s)
    lines.append(s)


def positions(df: pl.DataFrame) -> dict[str, np.ndarray]:
    fz = df["flow_z"].to_numpy()
    sign = df["flow_sign"].to_numpy()
    resid = df["resid"].to_numpy()
    f5 = df["flow5_z"].to_numpy()
    big = np.zeros(n)
    last_dir, last_i = 0.0, -10 ** 9
    for i in range(n):
        if not np.isnan(fz[i]) and abs(fz[i]) > 1:
            last_dir, last_i = np.sign(fz[i]), i
        big[i] = last_dir if i - last_i < 5 else 0.0
    big[np.isnan(fz)] = np.nan
    return {"R1 sign": sign, "R2 resid": np.sign(resid), "R3 trend5": np.sign(f5), "R4 big": big}


POS = positions(df)
CASH_END = date(2025, 7, 28)
rows, curves = [], {"Date": D[:-1]}
for grid, pcol in (("E1", "p_e1"), ("E0", "p16")):
    p = df[pcol].to_numpy()
    ret = p[1:] / p[:-1] - 1.0                      # period i: entry(i) -> entry(i+1)
    dates = np.array(D[:-1])
    for name, pos_full in POS.items():
        for mode in ("long/short", "long/flat"):
            pos = pos_full[:-1].copy()
            valid = ~np.isnan(pos)
            first = int(np.argmax(valid))
            assert valid[first:].all()
            pos, r, dd = pos[first:], ret[first:], dates[first:]
            if mode == "long/flat":
                pos = np.maximum(pos, 0.0)
            pnl = rule_pnl(pos, r, 10.0)
            m = rule_metrics(pnl, pos)
            pp, _ = rule_rotation_p(pos, r, 10.0)
            bh_pos = np.ones(len(r))
            mb = rule_metrics(rule_pnl(bh_pos, r, 10.0), bh_pos)
            rec = {"grid": grid, "rule": name, "mode": mode, "start": str(dd[0]), **m, "placebo_p": pp,
                   "bh_sharpe": mb["sharpe"], "bh_ann_ret": mb["ann_ret"], "bh_max_dd_usd": mb["max_dd_usd"]}
            for c in (5.0, 20.0):
                rec[f"sharpe_{int(c)}bps"] = rule_metrics(rule_pnl(pos, r, c), pos)["sharpe"]
            rec["sharpe_gross"] = rule_metrics(rule_pnl(pos, r, 0.0), pos)["sharpe"]
            is_cash = np.array([d <= CASH_END for d in dd])
            yr = np.array([d.year for d in dd])
            tr = (df["source"].to_numpy()[:-1][first:] == "transcribed_2026-11-29")
            for lab, msk in (("cash", is_cash), ("inkind", ~is_cash), ("y2024", yr == 2024), ("y2025", yr == 2025),
                             ("y2026", yr == 2026), ("ex_transcribed", ~tr)):
                sub = pnl[msk]
                rec[f"sharpe_{lab}"] = sub.mean() / sub.std(ddof=1) * np.sqrt(252) if sub.std(ddof=1) > 0 else np.nan
                rec[f"usd_{lab}"] = sub.sum()
            # long and short legs separately (gross of the shared cost)
            rec["usd_long_leg"] = float((1000 * np.where(pos > 0, pos * r, 0)).sum())
            rec["usd_short_leg"] = float((1000 * np.where(pos < 0, pos * r, 0)).sum())
            rows.append(rec)
            full = np.full(n - 1, np.nan)
            full[first:] = pnl
            curves[f"{grid}|{name}|{mode}"] = full
res = pl.DataFrame(rows)
res.write_csv(f"{out_dir}/rules.csv")
pl.DataFrame(curves).write_parquet(f"{out_dir}/rule_curves.parquet")

for grid in ("E1", "E0"):
    for mode in ("long/short", "long/flat"):
        sub = res.filter((pl.col("grid") == grid) & (pl.col("mode") == mode))
        say()
        say(f"== {grid} ({'tradeable, 09:30 ET next day' if grid == 'E1' else 'NOT tradeable, 16:00 ET same day'}), {mode}, 10 bps a side, 1,000 USD")
        say(f"{'rule':<11}{'Sharpe':>7}{'ann%':>7}{'maxDD$':>8}{'trades':>7}{'inMkt':>6}{'p_plac':>7}{'gross':>6}{'5bp':>6}{'20bp':>6} |{'cash':>6}{'inkind':>7}{'2024':>6}{'2025':>6}{'2026':>6}{'exTr':>6} |{'long$':>7}{'short$':>7}")
        for rw in sub.to_dicts():
            say(f"{rw['rule']:<11}{rw['sharpe']:>7.2f}{rw['ann_ret'] * 100:>7.1f}{rw['max_dd_usd']:>8.0f}{rw['trades']:>7}{rw['in_market']:>6.2f}{rw['placebo_p']:>7.3f}"
                f"{rw['sharpe_gross']:>6.2f}{rw['sharpe_5bps']:>6.2f}{rw['sharpe_20bps']:>6.2f} |{rw['sharpe_cash']:>6.2f}{rw['sharpe_inkind']:>7.2f}"
                f"{rw['sharpe_y2024']:>6.2f}{rw['sharpe_y2025']:>6.2f}{rw['sharpe_y2026']:>6.2f}{rw['sharpe_ex_transcribed']:>6.2f} |{rw['usd_long_leg']:>7.0f}{rw['usd_short_leg']:>7.0f}")
        b = sub.to_dicts()[0]
        say(f"   buy-and-hold on the R1 grid: Sharpe {b['bh_sharpe']:.2f}, {b['bh_ann_ret'] * 100:.1f}% a year, max drawdown {b['bh_max_dd_usd']:.0f} USD")
open(f"{out_dir}/rules_summary.txt", "w").write("\n".join(lines) + "\n")
