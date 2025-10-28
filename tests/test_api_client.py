from __future__ import annotations

import json
from typing import Any
from urllib import error, request

import pytest

from covid_client.api import CovidAPIClient, CovidAPIError


class DummyHTTPResponse:
    def __init__(self, status: int, payload: Any) -> None:
        self.status = status
        self._payload = payload

    def read(self) -> bytes:
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self) -> "DummyHTTPResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None


def test_summary_uses_cache(monkeypatch):
    calls: list[str] = []

    def fake_urlopen(req: request.Request, timeout: float):
        calls.append(req.full_url)
        return DummyHTTPResponse(200, {"value": 1})

    monkeypatch.setattr(request, "urlopen", fake_urlopen)

    client = CovidAPIClient("https://example.com", timeout=5, cache_ttl=30)
    assert client.get_summary() == {"value": 1}
    assert client.get_summary() == {"value": 1}
    assert calls == ["https://example.com/summary"]


def test_error_on_non_200_status(monkeypatch):
    def fake_urlopen(req: request.Request, timeout: float):
        return DummyHTTPResponse(500, {})

    monkeypatch.setattr(request, "urlopen", fake_urlopen)

    client = CovidAPIClient("https://example.com", timeout=5, cache_ttl=0)
    with pytest.raises(CovidAPIError):
        client.get_summary(use_cache=False)


def test_country_timeseries(monkeypatch):
    calls: list[str] = []

    def fake_urlopen(req: request.Request, timeout: float):
        calls.append(req.full_url)
        return DummyHTTPResponse(200, [{"Confirmed": 10}])

    monkeypatch.setattr(request, "urlopen", fake_urlopen)

    client = CovidAPIClient("https://example.com", timeout=5, cache_ttl=60)
    assert list(client.get_country_timeseries("brazil")) == [{"Confirmed": 10}]
    assert list(client.get_country_timeseries("brazil")) == [{"Confirmed": 10}]
    assert calls == ["https://example.com/dayone/country/brazil"]


def test_network_error(monkeypatch):
    def fake_urlopen(req: request.Request, timeout: float):
        raise error.URLError("boom")

    monkeypatch.setattr(request, "urlopen", fake_urlopen)

    client = CovidAPIClient("https://example.com", timeout=5, cache_ttl=0)
    with pytest.raises(CovidAPIError):
        client.get_summary(use_cache=False)
