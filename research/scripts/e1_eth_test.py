"""The Ether test, as fixed in eth/PREREG_ETH.md (with its amendment).

usage: e1_eth_test.py ETH_FLOWS_CSV ETH_HOURLY_DIR BTC_FLOWS_PARQUET HIST_CSV_GZ UPDATES_CSV RESULTS_DIR SCRIPTS_DIR
"""
import sys
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import polars as pl

eth_flows_path, eth_dir, btc_flows_path, hist_path, upd_path, out_dir, scripts_dir = sys.argv[1:8]
sys.path.insert(0, scripts_dir)
from stats import rule_metrics, rule_pnl, rule_rotation_p  # noqa: E402

ET = ZoneInfo("America/New_York")
lines = []


def say(s=""):
    print(s)
    lines.append(s)


def tstat(x):
    return x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))


# ---------------------------------------------------------------- inputs
fl = pl.read_csv(eth_flows_path, schema={"flow_date": pl.Date, "flow_usd_m": pl.Float64}).sort("flow_date")
D = fl["flow_date"].to_list()
n = len(D)
eth_flow = fl["flow_usd_m"].to_numpy()
btc = pl.read_parquet(btc_flows_path).select(flow_date="Date", btc_flow="Total")
joined = fl.join(btc, on="flow_date", how="left")
say(f"Ether flow days: {n}, {D[0]} .. {D[-1]}; of which also in the Bitcoin table: {joined['btc_flow'].is_not_null().sum()}")
btc_flow = joined["btc_flow"].to_numpy()

eth_px = pl.concat([pl.read_csv(f"{eth_dir}/eth-usd_1h_{y}.csv", columns=["open_time", "close"],
                                schema_overrides={"open_time": pl.Int64, "close": pl.Float64}) for y in (2024, 2025, 2026)])
eth_close_at = dict(zip((eth_px["open_time"] + 3600).to_list(), eth_px["close"].to_list()))       # keyed by the hour's END
START = int(datetime(2024, 7, 1, tzinfo=timezone.utc).timestamp())
schema = {"timestamp": pl.Int64, "close": pl.Float64}
btc_px = pl.concat([pl.read_csv(hist_path, columns=["timestamp", "close"], schema_overrides=schema).filter(pl.col("timestamp") >= START),
                    pl.read_csv(upd_path, columns=["timestamp", "close"], schema_overrides=schema)]).unique("timestamp")
btc_close_at = dict(zip((btc_px["timestamp"] + 60).to_list(), btc_px["close"].to_list()))         # keyed by the minute's END


def ten_am(day) -> int:
    return int(datetime.combine(day, time(10, 0), tzinfo=ET).timestamp())


entry_ts = np.array([ten_am(d + timedelta(days=1)) for d in D])            # 10:00 ET on the calendar day after the flow
session_ts = np.array([ten_am(d) for d in D])                              # 10:00 ET on the flow day itself
P = lambda book, ts: np.array([book.get(int(t), np.nan) for t in ts])      # noqa: E731
eth_e, btc_e = P(eth_close_at, entry_ts), P(btc_close_at, entry_ts)
eth_s = P(eth_close_at, session_ts)
say(f"missing prices: Ether at entry {int(np.isnan(eth_e).sum())}, Bitcoin at entry {int(np.isnan(btc_e).sum())}, Ether at session {int(np.isnan(eth_s).sum())}")

hours = np.concatenate([np.diff(entry_ts) / 3600, [np.nan]])
is_long = hours > 30
y_eth = np.concatenate([np.log(eth_e[1:] / eth_e[:-1]), [np.nan]])         # entry(t) -> entry(t+1)
y_btc = np.concatenate([np.log(btc_e[1:] / btc_e[:-1]), [np.nan]])
wait = np.concatenate([np.log(eth_s[1:] / eth_e[:-1]), [np.nan]])          # entry(t) -> 10:00 ET of the next session
s_eth, s_btc = np.sign(eth_flow), np.sign(np.nan_to_num(btc_flow, nan=0.0))
ok = ~np.isnan(y_eth) & (s_eth != 0)
years = np.array([d.year for d in D])
rng = np.random.default_rng(2026)


def describe(x):
    return f"n {len(x)}, mean {x.mean() * 1e4:+.1f} bps (t {tstat(x):.2f}), median {np.median(x) * 1e4:+.1f}, right direction {np.mean(x > 0):.1%}"


# ---------------------------------------------------------------- the one test that counts
say()
say("== THE TEST: long periods, Ether return in the direction of the Ether ETF flow sign")
m = ok & is_long
x = s_eth[m] * y_eth[m]
obs = x.mean()
shuffled = np.array([(rng.permutation(s_eth[m]) * y_eth[m]).mean() for _ in range(20000)])
p = (1 + np.sum(shuffled >= obs)) / 20001
say(f"   {describe(x)}")
say(f"   sign-shuffle p (one-sided, 20,000 draws): {p:.4f}")
grade = "REPLICATES" if obs > 0 and p < 0.05 else ("SAME SIGN, NOT SIGNIFICANT" if obs > 0 else "DOES NOT REPLICATE")
say(f"   grade by the pre-registered rule: {grade}")
say(f"   sd of a long-period Ether return: {y_eth[m].std() * 1e4:.0f} bps; inflow signs among these periods: {np.mean(s_eth[m] > 0):.1%}")

# ---------------------------------------------------------------- reported without a grade
say()
say("== 1. Ordinary periods")
mo = ok & ~is_long
say(f"   {describe(s_eth[mo] * y_eth[mo])}")
say()
say("== 2. The wait alone (entry -> 10:00 ET of the next session), long periods")
mw = m & ~np.isnan(wait)
say(f"   {describe(s_eth[mw] * wait[mw])}")
say()
say("== 3. By calendar year, long periods")
for yr in (2024, 2025, 2026):
    mm = m & (years == yr)
    say(f"   {yr}: {describe(s_eth[mm] * y_eth[mm])}")
xs = np.sort(x)[::-1]
say(f"   total {x.sum() * 1e4:.0f} bps; 5 best {xs[:5].sum() * 1e4:.0f}, 5 worst {xs[-5:].sum() * 1e4:.0f}; without the 5 best and 5 worst: mean {xs[5:-5].mean() * 1e4:+.1f} bps (t {tstat(xs[5:-5]):.2f})")

say()
say("== 4. Rules on Ether (entry 10:00 ET, long/short, 10 bps a side, 1,000 USD)")
ret = eth_e[1:] / eth_e[:-1] - 1.0
f5 = np.full(n, np.nan)
for i in range(4, n):
    f5[i] = eth_flow[i - 4:i + 1].sum()
lp = is_long[:-1]
for lab, pos_full, first in (("R1 sign of the last flow", s_eth, 0), ("R3 sign of the 5-day sum", np.sign(f5), 4)):
    pos, rr, lpp = pos_full[:-1][first:], ret[first:], lp[first:]
    pnl = rule_pnl(pos, rr, 10.0)
    met = rule_metrics(pnl, pos)
    pp = rule_rotation_p(pos, rr, 10.0)[0]
    say(f"   {lab}: Sharpe {met['sharpe']:.2f}, net {pnl.sum():+.0f} USD, changes of position {met['trades']}, rotation p {pp:.3f}; "
        f"ordinary periods {pnl[~lpp].sum():+.0f} USD ({int((~lpp).sum())}), long periods {pnl[lpp].sum():+.0f} USD ({int(lpp.sum())})")
bh = np.ones(len(ret))
say(f"   1,000 USD long re-set at each entry: Sharpe {rule_metrics(rule_pnl(bh, ret, 10.0), bh)['sharpe']:.2f}; Ether {eth_e[0]:,.0f} -> {eth_e[-1]:,.0f} ({(eth_e[-1] / eth_e[0] - 1) * 100:+.1f}%)")

say()
say("== 5. Independence from Bitcoin (long periods)")
mb = m & ~np.isnan(y_btc) & (s_btc != 0)
say(f"   correlation of Ether and Bitcoin long-period returns: {np.corrcoef(y_eth[mb], y_btc[mb])[0, 1]:.2f}; "
    f"the two flow signs agree on {np.mean(s_eth[mb] == s_btc[mb]):.1%} of them")
say(f"   a. Ether minus Bitcoin, in the direction of the Ether flow: {describe(s_eth[mb] * (y_eth[mb] - y_btc[mb]))}")
dis = mb & (s_eth != s_btc)
agr = mb & (s_eth == s_btc)
say(f"   b. flow signs differ: Ether in the direction of the Ether flow: {describe(s_eth[dis] * y_eth[dis])}")
say(f"      (the same number with the opposite sign is Ether in the direction of the Bitcoin flow)")
say(f"      flow signs agree:  Ether in the direction of both flows:   {describe(s_eth[agr] * y_eth[agr])}")
say(f"   c. Bitcoin on this window and clock, in the direction of the Bitcoin flow: {describe(s_btc[mb] * y_btc[mb])}")
say(f"      Ether in the direction of the Bitcoin flow:                             {describe(s_btc[mb] * y_eth[mb])}")
say(f"      Bitcoin in the direction of the Ether flow:                             {describe(s_eth[mb] * y_btc[mb])}")
open(f"{out_dir}/eth_test.txt", "w").write("\n".join(lines) + "\n")
