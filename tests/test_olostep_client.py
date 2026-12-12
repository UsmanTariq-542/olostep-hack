"""Olostep client tests. HTTP is mocked with httpx.MockTransport; responses are the real captures in tests/fixtures."""
import json
from pathlib import Path

import httpx
import pytest

from rivalbite.olostep.client import OlostepClient, OlostepError, SearchLink
from rivalbite.olostep.schemas import MENU_SCHEMA, REVIEWS_SCHEMA

FIX = Path(__file__).parent / "fixtures"
KEY = "test-key-123"


def fixture(name: str) -> dict:
    return json.loads((FIX / name).read_text(encoding="utf-8"))


def client_for(handler) -> OlostepClient:
    return OlostepClient(KEY, transport=httpx.MockTransport(handler))


def reply(body: dict, status: int = 200):
    return lambda request: httpx.Response(status, json=body)


async def test_scrape_sends_schema_and_auth_and_parses_menu():
    fx = fixture("eastern-oven.menu.json")
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        seen["path"] = request.url.path
        return httpx.Response(200, json=fx["response"])

    url = "https://foodpanda.pk/restaurant/xexe/eastern-oven-johar-town"
    result = await client_for(handler).scrape(url, schema=MENU_SCHEMA)

    assert seen["path"] == "/v1/scrapes"
    assert seen["auth"] == f"Bearer {KEY}"
    assert seen["body"]["url_to_scrape"] == url
    assert seen["body"]["llm_extract"] == {"schema": MENU_SCHEMA}
    assert "json" in seen["body"]["formats"]
    assert len(result.json_content["menu_items"]) == 33
    assert result.url == url


async def test_scrape_without_schema_asks_for_markdown_only():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"id": "scrape_1", "result": {"markdown_content": "# Hi"}})

    result = await client_for(handler).scrape("https://example.com")
    assert seen["body"]["formats"] == ["markdown"]
    assert "llm_extract" not in seen["body"]
    assert result.markdown == "# Hi"
    assert result.json_content is None


async def test_scrape_tolerates_empty_or_broken_json_content():
    for content in (None, "", "not json", "[1, 2]"):
        body = {"id": "s", "result": {"json_content": content, "markdown_content": "x"}}
        result = await client_for(reply(body)).scrape("https://x.test", schema=MENU_SCHEMA)
        assert result.json_content is None
        assert result.markdown == "x"


async def test_search_returns_links_from_fixture():
    fx = fixture("search.johar-town-pizza.json")
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=fx["response"])

    links = await client_for(handler).search(
        "best pizza restaurants in Johar Town Lahore", limit=10, include_domains=["foodpanda.pk"]
    )
    assert seen["body"] == {
        "query": "best pizza restaurants in Johar Town Lahore",
        "limit": 10,
        "include_domains": ["foodpanda.pk"],
    }
    assert len(links) == 10
    assert all(isinstance(link, SearchLink) and link.url.startswith("http") for link in links)


async def test_map_returns_urls():
    body = {"id": "map_1", "urls": ["https://a.test/menu", "https://a.test/about"], "urls_count": 2}
    urls = await client_for(reply(body)).map("https://a.test", top_n=50)
    assert urls == ["https://a.test/menu", "https://a.test/about"]


async def test_credits_balance():
    body = {"credits": 5143, "allow_usage": True}
    assert await client_for(reply(body)).credits() == 5143


@pytest.mark.parametrize(
    "status, needle",
    [(401, "API key"), (402, "credits"), (429, "rate"), (500, "500")],
)
async def test_http_errors_become_olostep_errors(status, needle):
    with pytest.raises(OlostepError) as err:
        await client_for(reply({"error": "nope"}, status)).scrape("https://x.test")
    assert err.value.status == status
    assert needle in str(err.value)
    assert KEY not in str(err.value)


async def test_network_failure_becomes_olostep_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out")

    with pytest.raises(OlostepError) as err:
        await client_for(handler).scrape("https://x.test")
    assert err.value.status is None


def test_schemas_match_the_captured_requests():
    assert MENU_SCHEMA == fixture("eastern-oven.menu.json")["request"]["llm_extract"]["schema"]
    assert REVIEWS_SCHEMA == fixture("eastern-oven.reviews.json")["request"]["llm_extract"]["schema"]


def test_client_requires_a_key():
    with pytest.raises(ValueError):
        OlostepClient("")
