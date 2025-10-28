from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List
from wsgiref.util import setup_testing_defaults

import pytest

from covid_client.app import CovidDashboardApp


class StubClient:
    def __init__(self, summary: Dict[str, Any], timeline: Dict[str, Iterable[Dict[str, Any]]]) -> None:
        self._summary = summary
        self._timeline = timeline

    def get_summary(self) -> Dict[str, Any]:
        return self._summary

    def get_country_timeseries(self, slug: str) -> Iterable[Dict[str, Any]]:
        return self._timeline.get(slug, [])


@pytest.fixture
def app(summary_data: Dict[str, Any], timeline_data: Dict[str, List[Dict[str, Any]]]):
    client = StubClient(summary_data, timeline_data)
    return CovidDashboardApp(lambda: client, data_source="stub://api")


@pytest.fixture
def summary_data() -> Dict[str, Any]:
    return {
        "Global": {
            "TotalConfirmed": 100,
            "NewConfirmed": 10,
            "TotalDeaths": 5,
            "NewDeaths": 1,
        },
        "Countries": [
            {
                "Country": "Brazil",
                "Slug": "brazil",
                "CountryCode": "BR",
                "TotalConfirmed": 50,
                "NewConfirmed": 5,
                "TotalDeaths": 2,
                "NewDeaths": 1,
            },
            {
                "Country": "Argentina",
                "Slug": "argentina",
                "CountryCode": "AR",
                "TotalConfirmed": 75,
                "NewConfirmed": 7,
                "TotalDeaths": 3,
                "NewDeaths": 0,
            },
        ],
    }


@pytest.fixture
def timeline_data() -> Dict[str, List[Dict[str, Any]]]:
    base_date = datetime(2023, 1, 1, tzinfo=timezone.utc)
    entries = []
    confirmed = 0
    deaths = 0
    for day in range(16):
        confirmed += day
        if day % 2 == 0:
            deaths += 1
        entries.append(
            {
                "Country": "Brazil",
                "Date": (base_date.replace(day=min(day + 1, 28))).isoformat(),
                "Confirmed": confirmed,
                "Deaths": deaths,
                "Recovered": day * 2,
                "Active": confirmed - deaths - day * 2,
            }
        )
    return {"brazil": entries}


def test_index_renders_summary(app):
    response = _invoke(app, "/")
    assert response["status"] == "200 OK"
    body = response["body"]
    assert "Global snapshot" in body
    assert "Brazil" in body
    assert "Argentina" in body


def test_index_filters_by_query(app):
    response = _invoke(app, "/", query="q=bra")
    body = response["body"]
    assert "Brazil" in body
    assert "Argentina" not in body


def test_country_detail_shows_history(app):
    response = _invoke(app, "/countries/brazil")
    assert response["status"] == "200 OK"
    body = response["body"]
    assert "Recent 14-day trend" in body
    assert "Total confirmed" in body


def test_country_detail_missing_data(app):
    response = _invoke(app, "/countries/unknown")
    assert response["status"].startswith("404")
    assert "No case data" in response["body"]


def _invoke(app, path: str, *, query: str = "") -> Dict[str, Any]:
    environ: Dict[str, Any] = {}
    setup_testing_defaults(environ)
    environ["PATH_INFO"] = path
    environ["QUERY_STRING"] = query

    captured: Dict[str, Any] = {}

    def start_response(status: str, headers):
        captured["status"] = status
        captured["headers"] = headers

    body = b"".join(app(environ, start_response))
    captured["body"] = body.decode("utf-8")
    return captured
