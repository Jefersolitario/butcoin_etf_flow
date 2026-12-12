"""The two outside inputs: the ETF flow table and the Bitcoin price. Public endpoints, no keys."""
from __future__ import annotations

import datetime as dt

import polars as pl
import requests

FLOWS_URL = "https://www.tftc.io/bitcoin-etf-flows/latest.json"
BINANCE_URL = "https://data-api.binance.vision/api/v3/klines"     # Binance spot public market data
WHO_WE_ARE = {"User-Agent": "butcoin_etf_flow paper trader (github.com/Jefersolitario/butcoin_etf_flow)"}


def get_json(url: str, **params: object) -> dict | list:
    """GET `url` and parse the JSON answer; an HTTP error raises."""
    answer = requests.get(url, params=params, headers=WHO_WE_ARE, timeout=30)
    answer.raise_for_status()
    return answer.json()


def recent_flows() -> pl.DataFrame:
    """Net flow of the last five sessions, oldest first: flow_date, flow_usd_m (USD millions, one decimal).

    Source: The Commoner Bitcoin ETF Tracker by TFTC, tftc.io/bitcoin-etf-flows (open JSON, CC BY 4.0),
    refreshed at 02:00 and 10:00 UTC. A session appears once its funds have reported.
    """
    sessions: list[dict] = get_json(FLOWS_URL)["recentSessions"]
    flows = pl.DataFrame({
        "flow_date": [dt.date.fromisoformat(session["date"]) for session in sessions],
        "flow_usd_m": [round(session["netFlowUsd"] / 1e6, 1) for session in sessions],
    }).sort("flow_date")
    if flows.height != 5 or flows["flow_date"].is_duplicated().any():
        raise ValueError(f"expected five distinct sessions, got {flows['flow_date'].to_list()}")
    return flows


def btc_usd(at: dt.datetime) -> float:
    """Bitcoin price at `at` (naive UTC): close of Binance spot's one-minute BTCUSDT candle that ends then.

    Priced in Tether (USDT), not US dollars. Binance only: if it does not answer, the run fails and the next one decides late.
    """
    candle_start_ms: int = (int(at.replace(tzinfo=dt.timezone.utc).timestamp()) // 60 * 60 - 60) * 1000
    candles: list[list] = get_json(BINANCE_URL, symbol="BTCUSDT", interval="1m", startTime=candle_start_ms,
                                   endTime=candle_start_ms, limit=1)
    (candle,) = [c for c in candles if c[0] == candle_start_ms]    # [open time ms, open, high, low, close, ...]
    return float(candle[4])
