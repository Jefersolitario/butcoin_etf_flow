"""The Bitcoin price source, against stand-in Binance answers: no network."""
from __future__ import annotations

import datetime as dt

import pytest
import requests

from etf_flow import sources

CANDLE_START_MS = 1_765_380_540_000     # 2025-12-10 15:29 UTC: the candle that ends at 15:30


class Answer:
    """A stand-in for `requests.Response`."""

    def __init__(self, payload: object, status: int = 200) -> None:
        self.payload, self.status = payload, status

    def raise_for_status(self) -> None:
        if self.status >= 400:
            raise requests.HTTPError(f"{self.status}")

    def json(self) -> object:
        return self.payload


def stand_in(payload: object, status: int = 200, asked: list[dict] | None = None):
    """A `requests.get` that records what it was asked in `asked` and returns `payload`."""
    asked = [] if asked is None else asked

    def get(url: str, params: dict, headers: dict, timeout: float) -> Answer:
        asked.append({"url": url, **params})
        return Answer(payload, status)
    return get


def test_close_of_the_binance_minute_that_ends_at_the_given_time(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[dict] = []
    candle = [CANDLE_START_MS, "92000.00", "92100.00", "91900.00", "92050.12", "12.3", CANDLE_START_MS + 59_999]
    monkeypatch.setattr(requests, "get", stand_in([candle], asked=asked))
    assert sources.btc_usd(dt.datetime(2025, 12, 10, 15, 30)) == 92050.12
    assert asked == [{"url": sources.BINANCE_URL, "symbol": "BTCUSDT", "interval": "1m",
                      "startTime": CANDLE_START_MS, "endTime": CANDLE_START_MS, "limit": 1}]


def test_no_price_when_binance_has_no_such_candle_or_does_not_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(requests, "get", stand_in([]))
    with pytest.raises(ValueError):
        sources.btc_usd(dt.datetime(2025, 12, 10, 15, 30))
    monkeypatch.setattr(requests, "get", stand_in([[CANDLE_START_MS - 60_000, "1", "1", "1", "91000", "1"]]))
    with pytest.raises(ValueError):                                     # a neighbouring minute is never taken
        sources.btc_usd(dt.datetime(2025, 12, 10, 15, 30))
    monkeypatch.setattr(requests, "get", stand_in({"code": 0, "msg": "Service unavailable"}, status=451))
    with pytest.raises(requests.HTTPError):
        sources.btc_usd(dt.datetime(2025, 12, 10, 15, 30))
