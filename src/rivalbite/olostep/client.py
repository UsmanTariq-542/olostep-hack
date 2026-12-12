"""Thin async wrapper around the Olostep HTTP API (search, scrape, map, credits).

Plain httpx on purpose: no SDK, so it works on any supported Python. The HTTP transport can be
injected, which is how tests run without network access.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Self

import httpx

BASE_URL = "https://api.olostep.com"


class OlostepError(Exception):
    """Any failed Olostep call. `status` is the HTTP status, or None for network errors."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class SearchLink:
    url: str
    title: str
    description: str


@dataclass(frozen=True)
class ScrapeResult:
    url: str
    json_content: dict | None  # parsed llm_extract output; None if absent or not a JSON object
    markdown: str | None
    scrape_id: str | None = None


_STATUS_HINTS = {
    401: "Olostep rejected the API key (check OLOSTEP_API_KEY)",
    402: "Olostep account is out of credits",
    429: "Olostep rate limit reached, retry later",
}


class OlostepClient:
    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = BASE_URL,
        timeout: float = 180.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        if not api_key:
            raise ValueError("an Olostep API key is required")
        self._http = httpx.AsyncClient(
            base_url=base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout,
            transport=transport,
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    async def _request(self, method: str, path: str, body: dict | None = None) -> dict[str, Any]:
        try:
            response = await self._http.request(method, path, json=body)
        except httpx.HTTPError as exc:
            raise OlostepError(f"network error calling Olostep: {type(exc).__name__}") from exc
        if response.status_code != 200:
            hint = _STATUS_HINTS.get(response.status_code, f"Olostep returned HTTP {response.status_code}")
            raise OlostepError(hint, status=response.status_code)
        try:
            data = response.json()
        except ValueError as exc:
            raise OlostepError("Olostep returned a response that is not JSON", status=200) from exc
        return data if isinstance(data, dict) else {}

    async def search(
        self, query: str, *, limit: int = 10, include_domains: list[str] | None = None
    ) -> list[SearchLink]:
        body: dict[str, Any] = {"query": query, "limit": limit}
        if include_domains:
            body["include_domains"] = include_domains
        data = await self._request("POST", "/v1/searches", body)
        links = (data.get("result") or {}).get("links") or []
        return [
            SearchLink(url=link["url"], title=link.get("title") or "", description=link.get("description") or "")
            for link in links
            if link.get("url")
        ]

    async def answer(self, task: str, json_format: dict) -> dict[str, Any]:
        """Ask Olostep Answers a question and get the result as JSON shaped like `json_format` (empty dict if unusable)."""
        data = await self._request("POST", "/v1/answers", {"task": task, "json_format": json_format})
        return _parse_json_object((data.get("result") or {}).get("json_content")) or {}

    async def scrape(
        self,
        url: str,
        *,
        schema: dict | None = None,
        wait_before_scraping_ms: int | None = None,
    ) -> ScrapeResult:
        """Scrape one page. With a schema, Olostep also runs llm_extract and returns parsed JSON."""
        body: dict[str, Any] = {"url_to_scrape": url, "formats": ["markdown"]}
        if schema is not None:
            body["formats"] = ["json", "markdown"]
            body["llm_extract"] = {"schema": schema}
        if wait_before_scraping_ms is not None:
            body["wait_before_scraping"] = wait_before_scraping_ms
        data = await self._request("POST", "/v1/scrapes", body)
        result = data.get("result") or {}
        return ScrapeResult(
            url=url,
            json_content=_parse_json_object(result.get("json_content")),
            markdown=result.get("markdown_content"),
            scrape_id=data.get("id"),
        )

    async def map(self, url: str, *, top_n: int | None = None, search_query: str | None = None) -> list[str]:
        """List URLs on a site (first page of results only)."""
        body: dict[str, Any] = {"url": url}
        if top_n is not None:
            body["top_n"] = top_n
        if search_query:
            body["search_query"] = search_query
        data = await self._request("POST", "/v1/maps", body)
        return [u for u in data.get("urls") or [] if isinstance(u, str)]

    async def credits(self) -> int:
        """Remaining credits. Free to call; a Run's cost is the balance before minus after."""
        data = await self._request("GET", "/user/credits/info")
        return int(data.get("credits", 0))


def _parse_json_object(raw: Any) -> dict | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        value = json.loads(raw)
    except ValueError:
        return None
    return value if isinstance(value, dict) else None
