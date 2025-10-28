from __future__ import annotations

import http.client
import json
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, Iterable, Optional


class CovidAPIError(RuntimeError):
    """Raised when the upstream COVID API fails to respond correctly."""


@dataclass
class _CacheItem:
    expires_at: float
    payload: Any


class CovidAPIClient:
    """HTTP client that talks to a COVID statistics API."""

    def __init__(
        self,
        base_url: str,
        timeout: float = 10.0,
        cache_ttl: int = 600,
        *,
        source_ip: Optional[str] = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.cache_ttl = cache_ttl
        self._cache: Dict[tuple[Any, ...], _CacheItem] = {}
        self._opener = _build_source_ip_opener(source_ip) if source_ip else None

    def get_summary(self, use_cache: bool = True) -> Dict[str, Any]:
        return self._cached_get(("summary",), "summary", use_cache=use_cache)

    def get_country_timeseries(self, slug: str, use_cache: bool = True) -> Iterable[Dict[str, Any]]:
        key = ("country", slug.lower())
        path = f"dayone/country/{slug}"
        return self._cached_get(key, path, use_cache=use_cache)

    # Internal helpers -------------------------------------------------
    def _cached_get(
        self,
        key: tuple[Any, ...],
        path: str,
        *,
        use_cache: bool = True,
    ) -> Any:
        if use_cache:
            cached = self._from_cache(key)
            if cached is not None:
                return cached

        payload = self._request(path)
        self._to_cache(key, payload, use_cache=use_cache)
        return payload

    def _request(self, path: str) -> Any:
        url = f"{self.base_url}/{path.lstrip('/')}"
        request = urllib.request.Request(url, headers={"Accept": "application/json"})
        opener = self._opener
        try:
            if opener is None:
                http_response = urllib.request.urlopen(request, timeout=self.timeout)
            else:
                http_response = opener.open(request, timeout=self.timeout)
            with http_response as response:
                if response.status != 200:
                    raise CovidAPIError(
                        f"COVID API returned unexpected status {response.status} for {path}"
                    )
                raw_body = response.read()
        except urllib.error.URLError as exc:  # pragma: no cover - network failures
            raise CovidAPIError("Unable to contact the COVID API server") from exc

        try:
            return json.loads(raw_body.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise CovidAPIError("COVID API did not return valid JSON data") from exc

    def _from_cache(self, key: tuple[Any, ...]) -> Any | None:
        if self.cache_ttl <= 0:
            return None

        item = self._cache.get(key)
        if not item:
            return None

        if item.expires_at > time.monotonic():
            return item.payload

        self._cache.pop(key, None)
        return None

    def _to_cache(self, key: tuple[Any, ...], payload: Any, *, use_cache: bool) -> None:
        if self.cache_ttl <= 0 or not use_cache:
            return

        self._cache[key] = _CacheItem(time.monotonic() + self.cache_ttl, payload)


def _build_source_ip_opener(source_ip: str) -> urllib.request.OpenerDirector:
    source_address = (source_ip, 0)
    handlers = [
        _SourceAddressHTTPHandler(source_address),
        _SourceAddressHTTPSHandler(source_address),
    ]
    return urllib.request.build_opener(*handlers)


class _SourceAddressHTTPHandler(urllib.request.HTTPHandler):
    def __init__(self, source_address: tuple[str, int]) -> None:
        super().__init__()
        self._source_address = source_address

    def http_open(self, req):  # type: ignore[override]
        return self.do_open(self._make_connection, req)

    def _make_connection(self, host, timeout=socket._GLOBAL_DEFAULT_TIMEOUT):
        return http.client.HTTPConnection(host, timeout=timeout, source_address=self._source_address)


class _SourceAddressHTTPSHandler(urllib.request.HTTPSHandler):
    def __init__(self, source_address: tuple[str, int]) -> None:
        super().__init__()
        self._source_address = source_address

    def https_open(self, req):  # type: ignore[override]
        return self.do_open(self._make_connection, req)

    def _make_connection(self, host, timeout=socket._GLOBAL_DEFAULT_TIMEOUT):
        return http.client.HTTPSConnection(
            host,
            timeout=timeout,
            source_address=self._source_address,
            context=self._context,
            check_hostname=self._check_hostname,
        )
