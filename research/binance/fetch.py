"""Download Binance spot BTCUSDT prices for every decision minute and every daily mark already in `data/`.

    python research/binance/fetch.py        (from the repository root, on a GitHub runner: it was run once through a
                                             temporary workflow, binance-fetch.yml, removed before merging)

Writes, next to this file:
    decision_prices.csv  decided_utc, binance_btcusdt: close of the one-minute candle that ends at decided_utc
    daily_closes.csv     date, binance_btcusdt: close of the daily candle, i.e. the price at 00:00 UTC the next day

Public market-data endpoint, no key, one request at a time with a pause between them. Standard library only.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

KLINES_URL = "https://data-api.binance.vision/api/v3/klines"
WHO_WE_ARE = {"User-Agent": "butcoin_etf_flow research (github.com/Jefersolitario/butcoin_etf_flow)"}
PAUSE_S = 0.25
HERE, DATA = Path(__file__).parent, Path("data")


def klines(interval: str, start_ms: int, end_ms: int, limit: int) -> list[list]:
    """Binance spot BTCUSDT candles opening between start_ms and end_ms: [open time ms, open, high, low, close, ...]."""
    query = urllib.parse.urlencode({"symbol": "BTCUSDT", "interval": interval, "startTime": start_ms, "endTime": end_ms, "limit": limit})
    with urllib.request.urlopen(urllib.request.Request(f"{KLINES_URL}?{query}", headers=WHO_WE_ARE), timeout=30) as answer:
        candles: list[list] = json.load(answer)
    time.sleep(PAUSE_S)
    return candles


def epoch_ms(moment: dt.datetime) -> int:
    return int(moment.replace(tzinfo=dt.timezone.utc).timestamp()) * 1000


def decision_prices() -> list[tuple[str, str]]:
    """Close of the one-minute candle that ends at each decision time (as `etf_flow.sources.btc_usd` takes it)."""
    rows = []
    for decision in csv.DictReader((DATA / "decisions.csv").open()):
        start_ms = epoch_ms(dt.datetime.fromisoformat(decision["decided_utc"]).replace(second=0, microsecond=0)) - 60_000
        (candle,) = [c for c in klines("1m", start_ms, start_ms, 1) if c[0] == start_ms]
        rows.append((decision["decided_utc"], candle[4]))
    return rows


def daily_closes() -> list[tuple[str, str]]:
    """Close of the daily candle of each marked date, fetched 1,000 days per request."""
    dates = [dt.date.fromisoformat(mark["date"]) for mark in csv.DictReader((DATA / "marks.csv").open())]
    closes: dict[str, str] = {}
    first = min(dates)
    while first <= max(dates):
        start = dt.datetime.combine(first, dt.time())
        for candle in klines("1d", epoch_ms(start), epoch_ms(start + dt.timedelta(days=999)), 1000):
            closes[str(dt.datetime.fromtimestamp(candle[0] / 1000, dt.timezone.utc).date())] = candle[4]
        first += dt.timedelta(days=1000)
    return [(str(day), closes[str(day)]) for day in dates]


def write(name: str, header: tuple[str, str], rows: list[tuple[str, str]]) -> None:
    with (HERE / name).open("w", newline="") as file:
        csv.writer(file).writerows([header, *rows])


if __name__ == "__main__":
    write("daily_closes.csv", ("date", "binance_btcusdt"), daily_closes())
    write("decision_prices.csv", ("decided_utc", "binance_btcusdt"), decision_prices())
    print("done")
