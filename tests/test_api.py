"""API tests: FastAPI TestClient against a throwaway schema. Olostep is faked. Skipped without DATABASE_URL."""
import json
import os
import uuid
from pathlib import Path

import psycopg
import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient

from rivalbite.api.deps import get_db, get_olostep, get_settings
from rivalbite.api.main import create_app
from rivalbite.config import Settings
from rivalbite.db.migrate import migrate
from rivalbite.olostep.client import ScrapeResult, SearchLink

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
URL = os.environ.get("DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="DATABASE_URL not set")

FIX = Path(__file__).parent / "fixtures"
EASTERN = "https://foodpanda.pk/restaurant/xexe/eastern-oven-johar-town"
DELISH = "https://foodpanda.pk/restaurant/odd7/delish-pizza-bar-johar-town"


def fixture(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))["response"]


class FakeOlostep:
    def __init__(self):
        self.searches: list[str] = []

    async def search(self, query, *, limit=10, include_domains=None):
        self.searches.append(query)
        links = fixture("search.johar-town-pizza.json")["result"]["links"]
        return [SearchLink(url=l["url"], title=l.get("title", ""), description="") for l in links]

    async def scrape(self, url, *, schema=None, wait_before_scraping_ms=None):
        name = "eastern-oven.reviews.json" if url.endswith("/reviews") else "eastern-oven.menu.json"
        r = fixture(name)["result"]
        return ScrapeResult(url=url, json_content=json.loads(r["json_content"]), markdown=r.get("markdown_content"))

    async def map(self, url, *, top_n=None, search_query=None):
        return []


@pytest.fixture
def env():
    schema = "test_" + uuid.uuid4().hex[:8]
    with psycopg.connect(URL, autocommit=True) as admin:
        admin.execute(f"CREATE SCHEMA {schema}")
        admin.execute(f"SET search_path TO {schema}")
        migrate(admin)
        app = create_app()
        fake = FakeOlostep()

        def db():
            conn = psycopg.connect(URL, autocommit=True, options=f"-c search_path={schema}")
            try:
                yield conn
            finally:
                conn.close()

        app.dependency_overrides[get_db] = db
        app.dependency_overrides[get_olostep] = lambda: fake
        app.dependency_overrides[get_settings] = lambda: Settings(jwt_secret="test-secret-that-is-long-enough-for-hs256-0123456789", database_url=URL)
        yield TestClient(app), fake, admin
        admin.execute(f"DROP SCHEMA {schema} CASCADE")


def signup(client, email="a@example.com", password="secret123"):
    r = client.post("/auth/signup", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def make_business(client, headers, **extra):
    body = {"name": "Eastern Oven", "service_area_id": "johar-town", **extra}
    r = client.post("/businesses", json=body, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


# ---------- health and reference data ----------
def test_health_and_reference_data(env):
    client, _, _ = env
    assert client.get("/health").json() == {"status": "ok", "fixtures_mode": False}
    headers = signup(client)
    areas = client.get("/service-areas", headers=headers).json()
    assert len(areas) == 8 and {"id", "name", "neighbours"} <= set(areas[0])
    assert any(b["id"] == "pizza_medium" for b in client.get("/basket", headers=headers).json())


# ---------- auth ----------
def test_signup_login_me_and_hashing(env):
    client, _, db = env
    headers = signup(client, "Owner@Example.com ")
    assert client.get("/me", headers=headers).json()["email"] == "owner@example.com"
    stored = db.execute("SELECT password_hash FROM owners").fetchone()[0]
    assert stored.startswith("$argon2") and "secret123" not in stored
    r = client.post("/auth/login", json={"email": "OWNER@example.com", "password": "secret123"})
    assert r.status_code == 200 and r.json()["token_type"] == "bearer"


def test_duplicate_wrong_password_and_missing_token(env):
    client, _, _ = env
    signup(client)
    assert client.post("/auth/signup", json={"email": "A@example.com", "password": "another1"}).status_code == 409
    assert client.post("/auth/login", json={"email": "a@example.com", "password": "wrong-pass"}).status_code == 401
    assert client.post("/auth/login", json={"email": "nobody@example.com", "password": "secret123"}).status_code == 401
    assert client.get("/businesses").status_code == 401
    assert client.get("/businesses", headers={"Authorization": "Bearer garbage"}).status_code == 401
    assert client.post("/auth/signup", json={"email": "not-an-email", "password": "secret123"}).status_code == 422


def test_owners_are_isolated(env):
    client, _, _ = env
    a, b = signup(client, "a@example.com"), signup(client, "b@example.com")
    bid = make_business(client, a)["id"]
    assert client.get("/businesses", headers=b).json() == []
    for method, path in [("get", f"/businesses/{bid}"), ("get", f"/businesses/{bid}/basket-prices"),
                         ("get", f"/businesses/{bid}/competitors"), ("post", f"/businesses/{bid}/competitors/discover"),
                         ("post", f"/businesses/{bid}/own-menu/extract")]:
        assert getattr(client, method)(path, headers=b).status_code == 404, path
    assert client.put(f"/businesses/{bid}/basket-prices", json={"prices": []}, headers=b).status_code == 404
    assert client.put(f"/businesses/{bid}/competitors", json={"competitors": []}, headers=b).status_code == 404
    assert client.get(f"/businesses/{bid}", headers=a).status_code == 200


def test_demo_fallback_runs_without_a_token(env):
    client, _, _ = env
    client.app.dependency_overrides[get_settings] = lambda: Settings(
        jwt_secret="test-secret-that-is-long-enough-for-hs256-0123456789", database_url=URL, auth_disabled_demo=True)
    assert client.get("/businesses").status_code == 200
    assert client.get("/me").json()["email"] == "demo@rivalbite.local"


# ---------- business setup ----------
def test_create_and_list_business(env):
    client, _, _ = env
    h = signup(client)
    assert client.post("/businesses", json={"name": "X", "service_area_id": "mars"}, headers=h).status_code == 422
    b = make_business(client, h, website="https://eastern.example", foodpanda_url=EASTERN)
    assert b["id"] and b["service_area_id"] == "johar-town"
    assert client.get("/businesses", headers=h).json()[0]["id"] == b["id"]
    assert client.get("/businesses/9999", headers=h).status_code == 404


def test_basket_prices_are_replaced_and_validated(env):
    client, _, _ = env
    h = signup(client)
    bid = make_business(client, h)["id"]
    url = f"/businesses/{bid}/basket-prices"
    assert client.get(url, headers=h).json() == []
    price = lambda item, pkr, **kw: {"basket_item_id": item, "price_pkr": pkr, "source": "manual", **kw}  # noqa: E731
    r = client.put(url, json={"prices": [price("fries", 400), price("wings", None)]}, headers=h)
    assert r.status_code == 200
    assert [p["basket_item_id"] for p in r.json()] == ["fries"]  # blank prices are not stored
    client.put(url, json={"prices": [price("pizza_medium", 1290, is_minimum=True)]}, headers=h)
    stored = client.get(url, headers=h).json()
    assert [(p["basket_item_id"], p["price_pkr"], p["is_minimum"]) for p in stored] == [("pizza_medium", 1290, True)]
    assert client.put(url, json={"prices": []}, headers=h).json() == []  # empty Basket is allowed
    assert client.put(url, json={"prices": [price("fries", 0)]}, headers=h).status_code == 422
    assert client.put(url, json={"prices": [price("fries", -5)]}, headers=h).status_code == 422
    assert client.put(url, json={"prices": [price("no_such_item", 100)]}, headers=h).status_code == 422


def test_own_menu_extract_from_foodpanda(env):
    client, _, db = env
    h = signup(client)
    bid = make_business(client, h, foodpanda_url=EASTERN)["id"]
    r = client.post(f"/businesses/{bid}/own-menu/extract", json=None, headers=h)
    assert r.status_code == 200, r.text
    prices = {p["basket_item_id"]: p for p in r.json()}
    assert len(prices) == len(client.get("/basket", headers=h).json())  # one row per Basket Item
    assert prices["zinger_burger"]["price_pkr"] == 500 and prices["zinger_burger"]["source"] == "foodpanda"
    assert prices["fries"]["price_pkr"] == 400
    assert prices["lasagna"]["price_pkr"] is None
    assert db.execute("SELECT count(*) FROM snapshots").fetchone()[0] == 1  # menu and reviews are one cached Snapshot
    client.post(f"/businesses/{bid}/own-menu/extract", json=None, headers=h)
    assert db.execute("SELECT count(*) FROM snapshots").fetchone()[0] == 1  # second call came from the cache


def test_own_menu_extract_without_any_source_returns_blank_prices(env):
    client, _, _ = env
    h = signup(client)
    bid = make_business(client, h)["id"]
    prices = client.post(f"/businesses/{bid}/own-menu/extract", json=None, headers=h).json()
    assert prices and all(p["price_pkr"] is None for p in prices)


# ---------- competitors ----------
def test_discover_proposes_four_foodpanda_restaurants(env):
    client, fake, _ = env
    h = signup(client)
    bid = make_business(client, h, foodpanda_url=DELISH)["id"]
    r = client.post(f"/businesses/{bid}/competitors/discover", headers=h)
    assert r.status_code == 200, r.text
    found = r.json()
    assert len(found) == 4
    urls = [c["foodpanda_url"] for c in found]
    assert len(set(urls)) == 4 and DELISH not in urls
    assert all(u.startswith("https://foodpanda.pk/restaurant/") and "/reviews" not in u and "?" not in u for u in urls)
    assert all(c["name"] and c["included"] for c in found)
    assert any("Johar Town" in q for q in fake.searches)


def test_discover_works_for_a_business_not_on_foodpanda(env):
    client, _, _ = env
    h = signup(client)
    bid = make_business(client, h, website="https://eastern.example")["id"]
    assert len(client.post(f"/businesses/{bid}/competitors/discover", headers=h).json()) == 4


def test_competitor_set_save_edit_and_limits(env):
    client, _, _ = env
    h = signup(client)
    bid = make_business(client, h)["id"]
    url = f"/businesses/{bid}/competitors"
    assert client.get(url, headers=h).json() == []
    caprinos = "https://foodpanda.pk/restaurant/v70a/caprinos-johar-town"
    r = client.put(url, json={"competitors": [
        {"name": "", "foodpanda_url": DELISH + "/?srsltid=x"},
        {"name": "Caprinos", "foodpanda_url": caprinos, "included": False}]}, headers=h)
    assert r.status_code == 200, r.text
    saved = client.get(url, headers=h).json()
    assert [(c["foodpanda_url"], c["included"]) for c in saved] == [(DELISH, True), (caprinos, False)]
    assert saved[0]["name"] == "Delish Pizza Bar Johar Town"  # filled from the URL slug
    assert all(c["id"] for c in saved)
    r = client.put(url, json={"competitors": [{"name": "Delish", "foodpanda_url": DELISH}]}, headers=h)
    assert len(client.get(url, headers=h).json()) == 1  # replaced, not appended


def test_competitor_set_rejects_bad_input(env):
    client, _, _ = env
    h = signup(client)
    url = f"/businesses/{make_business(client, h)['id']}/competitors"
    r = client.put(url, json={"competitors": [{"name": "X", "foodpanda_url": "https://example.com/pizza"}]}, headers=h)
    assert r.status_code == 422 and "Foodpanda" in r.text
    six = [{"name": f"R{i}", "foodpanda_url": f"https://foodpanda.pk/restaurant/a{i}/r{i}"} for i in range(6)]
    assert client.put(url, json={"competitors": six}, headers=h).status_code == 422
    dup = [{"name": "A", "foodpanda_url": DELISH}, {"name": "B", "foodpanda_url": DELISH + "/"}]
    assert client.put(url, json={"competitors": dup}, headers=h).status_code == 422


def test_weak_jwt_secret_is_refused(env):
    client, _, _ = env
    client.app.dependency_overrides[get_settings] = lambda: Settings(jwt_secret="change-me", database_url=URL)
    assert client.post("/auth/signup", json={"email": "a@example.com", "password": "secret123"}).status_code == 503
    client.app.dependency_overrides[get_settings] = lambda: Settings(jwt_secret="short", database_url=URL)
    assert client.post("/auth/login", json={"email": "a@example.com", "password": "secret123"}).status_code == 503


def test_business_links_are_validated_and_long_passwords_refused(env):
    client, _, _ = env
    h = signup(client)
    body = {"name": "X", "service_area_id": "johar-town"}
    assert client.post("/businesses", headers=h, json={**body, "foodpanda_url": "https://evil.example/restaurant/a/b"}).status_code == 422
    assert client.post("/businesses", headers=h, json={**body, "website": "ftp://x.test"}).status_code == 422
    ok = client.post("/businesses", headers=h, json={**body, "foodpanda_url": "https://www.foodpanda.pk/restaurant/xexe/eastern-oven-johar-town/reviews"})
    assert ok.status_code == 200 and ok.json()["foodpanda_url"] == EASTERN
    assert client.post("/auth/signup", json={"email": "b@example.com", "password": "x" * 200}).status_code == 422
    bid = ok.json()["id"]
    r = client.put(f"/businesses/{bid}/basket-prices", headers=h, json={"prices": [{"basket_item_id": "fries", "price_pkr": 99_999_999_999, "source": "manual"}]})
    assert r.status_code == 422


def test_token_without_expiry_is_rejected(env):
    import jwt
    client, _, _ = env
    secret = "test-secret-that-is-long-enough-for-hs256-0123456789"
    h = signup(client)
    forged = jwt.encode({"sub": "1"}, secret, "HS256")  # validly signed but never expires
    assert client.get("/me", headers={"Authorization": "Bearer " + forged}).status_code == 401
    assert client.get("/me", headers=h).status_code == 200


def test_business_can_be_edited_and_new_foodpanda_link_resets_read_prices(env):
    client, _, admin = env
    h = signup(client)
    bid = make_business(client, h, website="https://eastern.example")["id"]
    client.put(f"/businesses/{bid}/basket-prices", headers=h, json={"prices": [
        {"basket_item_id": "fries", "price_pkr": 400, "source": "website"},
        {"basket_item_id": "wings", "price_pkr": 500, "source": "manual"}]})
    same = client.put(f"/businesses/{bid}", headers=h, json={"name": "Eastern Oven 2", "website": "https://eastern.example", "service_area_id": "johar-town"})
    assert same.status_code == 200 and same.json()["name"] == "Eastern Oven 2"
    assert len(client.get(f"/businesses/{bid}/basket-prices", headers=h).json()) == 2   # link unchanged: prices kept
    moved = client.put(f"/businesses/{bid}", headers=h, json={"name": "Eastern Oven", "website": "https://eastern.example",
                                                            "foodpanda_url": EASTERN, "service_area_id": "johar-town"})
    assert moved.json()["foodpanda_url"] == EASTERN
    kept = client.get(f"/businesses/{bid}/basket-prices", headers=h).json()
    assert [(p["basket_item_id"], p["source"]) for p in kept] == [("wings", "manual")]


def test_editing_validates_and_is_private_to_the_owner(env):
    client, _, _ = env
    h = signup(client)
    bid = make_business(client, h)["id"]
    body = {"name": "X", "service_area_id": "johar-town"}
    assert client.put(f"/businesses/{bid}", headers=h, json={**body, "foodpanda_url": "https://evil.example/restaurant/a/b"}).status_code == 422
    assert client.put(f"/businesses/{bid}", headers=h, json={**body, "service_area_id": "nowhere"}).status_code == 422
    other = signup(client, "b@example.com")
    assert client.put(f"/businesses/{bid}", headers=other, json=body).status_code == 404
