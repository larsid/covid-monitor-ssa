from __future__ import annotations

import os
from datetime import datetime
from typing import Any, Callable, Dict, Iterable, List, Tuple
from urllib.parse import parse_qs

from .api import CovidAPIClient, CovidAPIError
from .render import CountryRow, HistoryRow, render_country, render_error, render_index


class CovidDashboardApp:
    """Minimal WSGI application that renders the COVID dashboard."""

    def __init__(self, client_factory: Callable[[], CovidAPIClient], *, data_source: str) -> None:
        self._client_factory = client_factory
        self._client: CovidAPIClient | None = None
        self.data_source = data_source

    # WSGI callable -----------------------------------------------------
    def __call__(self, environ: Dict[str, Any], start_response: Callable[[str, List[Tuple[str, str]]], None]):
        path = environ.get("PATH_INFO", "") or "/"
        if path == "/":
            return self._handle_index(environ, start_response)
        if path.startswith("/countries/"):
            slug = path[len("/countries/"):]
            if not slug:
                return self._respond_not_found(start_response)
            return self._handle_country(slug, start_response)
        if path == "/favicon.ico":
            start_response("204 No Content", [])
            return [b""]
        return self._respond_not_found(start_response)

    # Route handlers ----------------------------------------------------
    def _handle_index(self, environ, start_response):
        query_string = environ.get("QUERY_STRING", "")
        params = parse_qs(query_string)
        query = params.get("q", [""])[0].strip()

        try:
            summary = self._get_client().get_summary()
        except CovidAPIError as exc:
            body = render_error(str(exc), status="503 Service Unavailable", data_source=self.data_source)
            start_response("503 Service Unavailable", [("Content-Type", "text/html; charset=utf-8")])
            return [body.encode("utf-8")]

        global_stats = summary.get("Global", {})
        countries = summary.get("Countries", [])
        country_rows = _prepare_countries(countries, query)

        body = render_index(
            query=query,
            global_stats=global_stats,
            countries=country_rows,
            data_source=self.data_source,
        )
        start_response("200 OK", [("Content-Type", "text/html; charset=utf-8")])
        return [body.encode("utf-8")]

    def _handle_country(self, slug: str, start_response):
        try:
            timeline = list(self._get_client().get_country_timeseries(slug))
        except CovidAPIError as exc:
            body = render_error(str(exc), status="503 Service Unavailable", data_source=self.data_source)
            start_response("503 Service Unavailable", [("Content-Type", "text/html; charset=utf-8")])
            return [body.encode("utf-8")]

        if not timeline:
            body = render_error(
                f"No case data available for country '{slug}'.",
                status="404 Not Found",
                data_source=self.data_source,
            )
            start_response("404 Not Found", [("Content-Type", "text/html; charset=utf-8")])
            return [body.encode("utf-8")]

        latest = timeline[-1]
        history = _prepare_history(timeline)
        body = render_country(slug=slug, latest=latest, history=history, data_source=self.data_source)
        start_response("200 OK", [("Content-Type", "text/html; charset=utf-8")])
        return [body.encode("utf-8")]

    # Helpers -----------------------------------------------------------
    def _respond_not_found(self, start_response):
        body = render_error("The requested resource was not found.", status="404 Not Found", data_source=self.data_source)
        start_response("404 Not Found", [("Content-Type", "text/html; charset=utf-8")])
        return [body.encode("utf-8")]

    def _get_client(self) -> CovidAPIClient:
        if self._client is None:
            self._client = self._client_factory()
        return self._client


def _prepare_countries(countries: Iterable[Dict[str, Any]], query: str) -> List[CountryRow]:
    filtered: List[Dict[str, Any]] = []
    lowered = query.lower()
    for country in countries:
        name = str(country.get("Country", ""))
        slug = str(country.get("Slug", ""))
        code = str(country.get("CountryCode", ""))
        if query and lowered not in name.lower() and lowered not in slug.lower() and lowered not in code.lower():
            continue
        filtered.append(country)

    filtered.sort(key=lambda item: int(item.get("TotalConfirmed", 0) or 0), reverse=True)

    return [
        CountryRow(
            name=str(item.get("Country", "Unknown")),
            slug=str(item.get("Slug", "")),
            total_confirmed=int(item.get("TotalConfirmed", 0) or 0),
            new_confirmed=int(item.get("NewConfirmed", 0) or 0),
            total_deaths=int(item.get("TotalDeaths", 0) or 0),
            new_deaths=int(item.get("NewDeaths", 0) or 0),
        )
        for item in filtered
    ]


def _prepare_history(timeline: List[Dict[str, Any]]) -> List[HistoryRow]:
    if len(timeline) <= 1:
        entry = timeline[-1]
        return [
            HistoryRow(
                date=_parse_date(entry.get("Date")),
                confirmed=int(entry.get("Confirmed", 0) or 0),
                new_confirmed=None,
                deaths=int(entry.get("Deaths", 0) or 0),
                new_deaths=None,
                recovered=int(entry.get("Recovered", 0) or 0),
                active=int(entry.get("Active", 0) or 0),
            )
        ]

    recent = timeline[-15:]
    rows: List[HistoryRow] = []
    for previous, current in zip(recent, recent[1:]):
        rows.append(
            HistoryRow(
                date=_parse_date(current.get("Date")),
                confirmed=int(current.get("Confirmed", 0) or 0),
                new_confirmed=_delta(previous.get("Confirmed"), current.get("Confirmed")),
                deaths=int(current.get("Deaths", 0) or 0),
                new_deaths=_delta(previous.get("Deaths"), current.get("Deaths")),
                recovered=int(current.get("Recovered", 0) or 0),
                active=int(current.get("Active", 0) or 0),
            )
        )
    return rows


def _parse_date(value) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _delta(previous, current) -> int | None:
    try:
        return int(current or 0) - int(previous or 0)
    except (TypeError, ValueError):
        return None


def create_app(config: Dict[str, any] | None = None) -> CovidDashboardApp:
    config = config or {}
    env_base_url = os.environ.get("COVID_APP_API_URL", "https://127.0.0.1:8000")
    env_timeout = float(os.environ.get("COVID_API_TIMEOUT", 10))
    env_cache_ttl = int(os.environ.get("COVID_CACHE_TTL", 600))
    env_source_ip = os.environ.get("BIND_IP")

    base_url = config.get("COVID_APP_API_URL", env_base_url)
    timeout = config.get("COVID_API_TIMEOUT", env_timeout)
    cache_ttl = config.get("COVID_CACHE_TTL", env_cache_ttl)
    source_ip = config.get("BIND_IP", env_source_ip)

    def factory() -> CovidAPIClient:
        return CovidAPIClient(
            base_url=base_url,
            timeout=timeout,
            cache_ttl=cache_ttl,
            source_ip=source_ip,
        )

    app = CovidDashboardApp(factory, data_source=base_url)
    return app
