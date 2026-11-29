"""The two outside inputs: the ETF flow table and the Bitcoin price. Public endpoints, no keys."""
from __future__ import annotations

import datetime as dt

import polars as pl
import requests

FLOWS_URL = "https://www.tftc.io/bitcoin-etf-flows/latest.json"
BITSTAMP_URL = "https://www.bitstamp.net/api/v2/ohlc/btcusd/"
COINBASE_URL = "https://api.exchange.coinbase.com/products/BTC-USD/candles"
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
    """Bitcoin price at `at` (naive UTC): close of the one-minute candle that ends then. Bitstamp, else Coinbase."""
    candle_start: int = int(at.replace(tzinfo=dt.timezone.utc).timestamp()) // 60 * 60 - 60
    errors: list[str] = []
    for venue in (_bitstamp_close, _coinbase_close):
        try:
            return venue(candle_start)
        except Exception as error:  # noqa: BLE001 - any failure of one venue falls through to the next
            errors.append(f"{venue.__name__}: {error!r}")
    raise RuntimeError(f"no Bitcoin price for {at}: {errors}")


def _bitstamp_close(candle_start: int) -> float:
    candles: list[dict] = get_json(BITSTAMP_URL, step=60, limit=1, start=candle_start, end=candle_start)["data"]["ohlc"]
    (candle,) = [c for c in candles if int(c["timestamp"]) == candle_start]
    return float(candle["close"])


def _coinbase_close(candle_start: int) -> float:
    minute: str = dt.datetime.fromtimestamp(candle_start, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    candles: list[list[float]] = get_json(COINBASE_URL, granularity=60, start=minute, end=minute)
    (candle,) = [c for c in candles if c[0] == candle_start]      # [time, low, high, open, close, volume]
    return float(candle[4])
