"""Fixtures mode: the product runs from real captured Olostep responses, offline."""
import pytest
from test_api import DELISH, EASTERN, URL, env, make_business, signup  # noqa: F401  (env is a pytest fixture)

from rivalbite.api.deps import get_olostep, get_settings
from rivalbite.config import Settings
from rivalbite.olostep.client import OlostepError
from rivalbite.olostep.fixtures_client import FixturesOlostep
from rivalbite.seed import seed_demo

LONG_SECRET = "test-secret-that-is-long-enough-for-hs256-0123456789"


async def test_fixture_client_answers_scrapes_and_searches():
    client = FixturesOlostep()
    menu = await client.scrape(EASTERN + "/?srsltid=abc", schema={})
    assert len(menu.json_content["menu_items"]) >= 20
    reviews = await client.scrape(EASTERN + "/reviews")
    assert reviews.json_content["reviews"]
    assert len(await client.search("pizza in Johar Town", limit=3)) == 3
    assert await client.map("https://x.test") == [] and await client.credits() == 0


async def test_missing_fixture_is_a_controlled_failure():
    with pytest.raises(OlostepError) as err:
        await FixturesOlostep().scrape("https://foodpanda.pk/restaurant/zzzz/not-captured")
    assert err.value.status == 404


async def test_dependency_picks_fixtures_when_the_flag_is_on():
    gen = get_olostep(Settings(fixtures_mode=True))
    assert isinstance(await anext(gen), FixturesOlostep)
    await gen.aclose()


@pytest.mark.skipif(not URL, reason="DATABASE_URL not set")
def test_whole_setup_flow_runs_offline_without_any_olostep_key(env):  # noqa: F811
    client, _, _ = env
    app = client.app
    del app.dependency_overrides[get_olostep]  # use the real dependency, in fixtures mode
    app.dependency_overrides[get_settings] = lambda: Settings(jwt_secret=LONG_SECRET, database_url=URL, fixtures_mode=True)
    assert client.get("/health").json() == {"status": "ok", "fixtures_mode": True}
    h = signup(client)
    bid = make_business(client, h, foodpanda_url=EASTERN)["id"]
    found = client.post(f"/businesses/{bid}/competitors/discover", headers=h).json()
    assert len(found) >= 2 and EASTERN not in [c["foodpanda_url"] for c in found]
    prices = {p["basket_item_id"]: p["price_pkr"] for p in client.post(f"/businesses/{bid}/own-menu/extract", headers=h).json()}
    assert prices["zinger_burger"] == 500


@pytest.mark.skipif(not URL, reason="DATABASE_URL not set")
async def test_seed_creates_the_demo_account_and_is_repeatable(env):  # noqa: F811
    _, _, admin = env
    first = await seed_demo(admin, "demo-pass-1")
    second = await seed_demo(admin, "demo-pass-1")
    assert first == second
    one = lambda sql: admin.execute(sql).fetchone()[0]  # noqa: E731
    assert one("SELECT count(*) FROM owners") == 1 and one("SELECT count(*) FROM businesses") == 1
    assert one("SELECT count(*) FROM competitors") == 3
    assert admin.execute("SELECT price_pkr FROM basket_prices WHERE basket_item_id = 'zinger_burger'").fetchone()[0] == 500
    assert one("SELECT password_hash FROM owners").startswith("$argon2")
