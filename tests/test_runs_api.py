"""Run flow through the API in fixtures mode (offline, no Groq). Throwaway schema; skipped without DATABASE_URL."""
from contextlib import asynccontextmanager

import psycopg
import pytest
from test_api import EASTERN, URL, env, make_business, signup  # noqa: F401

from rivalbite.api.deps import get_run_context, get_settings
from rivalbite.config import Settings
from rivalbite.olostep.fixtures_client import FixturesOlostep
from rivalbite.runs.orchestrator import RunContext, can_transition, mark_stale_runs

pytestmark = pytest.mark.skipif(not URL, reason="DATABASE_URL not set")
SECRET = "test-secret-that-is-long-enough-for-hs256-0123456789"
CAPRINOS = "https://foodpanda.pk/restaurant/v70a/caprinos-johar-town"
PAPA = "https://foodpanda.pk/restaurant/u3bx/papa-johns-johar-town"
DELISH = "https://foodpanda.pk/restaurant/odd7/delish-pizza-bar-johar-town"


@asynccontextmanager
async def no_groq():
    yield None


def setup_app(env, schema_of):  # noqa: F811
    client, _, admin = env
    schema = admin.execute("SHOW search_path").fetchone()[0].split(",")[0].strip()
    settings = Settings(jwt_secret=SECRET, database_url=URL, fixtures_mode=True)
    ctx = RunContext(settings, lambda: psycopg.connect(URL, autocommit=True, options=f"-c search_path={schema}"),
                     FixturesOlostep, no_groq)
    client.app.dependency_overrides[get_settings] = lambda: settings
    client.app.dependency_overrides[get_run_context] = lambda: ctx
    return client, ctx


def business(client, h, comps):
    bid = make_business(client, h, foodpanda_url=EASTERN)["id"]
    client.put(f"/businesses/{bid}/basket-prices", headers=h, json={"prices": [
        {"basket_item_id": "fries", "price_pkr": 900, "source": "manual"}]})
    client.put(f"/businesses/{bid}/competitors", headers=h,
               json={"competitors": [{"name": n, "foodpanda_url": u} for n, u in comps]})
    return bid


def test_transition_rules():
    assert can_transition("queued", "running") and can_transition("running", "completed")
    assert not can_transition("completed", "running") and not can_transition("failed", "completed")


def test_full_run_produces_a_brief_with_evidence(env):  # noqa: F811
    client, _ = setup_app(env, None)
    h = signup(client)
    bid = business(client, h, [("Caprinos", CAPRINOS), ("Papa Johns", PAPA), ("Delish", DELISH)])
    started = client.post(f"/businesses/{bid}/runs", headers=h)
    assert started.status_code == 202
    run = client.get(f"/runs/{started.json()['id']}", headers=h).json()
    assert run["status"] == "completed" and {p["status"] for p in run["progress"]} == {"done"}
    brief = client.get(f"/runs/{run['id']}/brief", headers=h).json()
    assert brief["prose_available"] is False and brief["change_log"] is None
    assert brief["actions"] and all(a["evidence"] and a["title"] and a["why"] for a in brief["actions"])
    assert [a["rank"] for a in brief["actions"]] == list(range(1, len(brief["actions"]) + 1))
    assert len(client.get(f"/businesses/{bid}/runs", headers=h).json()) == 1


def test_second_run_has_a_change_log(env):  # noqa: F811
    client, _ = setup_app(env, None)
    h = signup(client)
    bid = business(client, h, [("Caprinos", CAPRINOS), ("Papa Johns", PAPA)])
    client.post(f"/businesses/{bid}/runs", headers=h)
    second = client.post(f"/businesses/{bid}/runs", headers=h).json()["id"]
    brief = client.get(f"/runs/{second}/brief", headers=h).json()
    assert brief["change_log"]["changes"] == [] and brief["change_log"]["previous_run_id"]


def test_failed_competitor_is_reported_and_too_few_ends_insufficient(env):  # noqa: F811
    client, _ = setup_app(env, None)
    h = signup(client)
    bid = business(client, h, [("Caprinos", CAPRINOS), ("Papa Johns", PAPA), ("Ghost", "https://foodpanda.pk/restaurant/zzzz/ghost")])
    run_id = client.post(f"/businesses/{bid}/runs", headers=h).json()["id"]
    brief = client.get(f"/runs/{run_id}/brief", headers=h).json()
    assert [u["name"] for u in brief["unavailable"]] == ["Ghost"]
    assert {p["name"]: p["status"] for p in client.get(f"/runs/{run_id}", headers=h).json()["progress"]}["Ghost"] == "failed"

    bid2 = business(client, h, [("Caprinos", CAPRINOS), ("Ghost", "https://foodpanda.pk/restaurant/zzzz/ghost")])
    run2 = client.post(f"/businesses/{bid2}/runs", headers=h).json()["id"]
    assert client.get(f"/runs/{run2}", headers=h).json()["status"] == "insufficient_data"
    assert client.get(f"/runs/{run2}/brief", headers=h).status_code == 409


def test_start_needs_two_competitors_and_isolates_owners(env):  # noqa: F811
    client, _ = setup_app(env, None)
    h = signup(client)
    bid = make_business(client, h)["id"]
    assert client.post(f"/businesses/{bid}/runs", headers=h).status_code == 409
    other = signup(client, "b@example.com")
    assert client.post(f"/businesses/{bid}/runs", headers=other).status_code == 404
    assert client.get("/runs/999", headers=h).status_code == 404


def test_stale_runs_are_failed_on_restart(env):  # noqa: F811
    client, ctx = setup_app(env, None)
    h = signup(client)
    bid = make_business(client, h)["id"]
    _, _, admin = env
    admin.execute("INSERT INTO runs (business_id, status) VALUES (%s, 'running')", (bid,))
    assert mark_stale_runs(admin) == 1
    assert admin.execute("SELECT status FROM runs").fetchone()[0] == "failed"


async def test_seed_demo_run_gives_a_ready_brief(env):  # noqa: F811
    from dataclasses import replace

    from rivalbite.seed import seed_demo, seed_demo_run
    _, _, admin = env
    schema = admin.execute("SHOW search_path").fetchone()[0].split(",")[0].strip()
    bid = await seed_demo(admin, "demo-pass")
    settings = Settings(jwt_secret=SECRET, database_url=URL + ("&" if "?" in URL else "?") + f"options=-csearch_path%3D{schema}")
    run_id = await seed_demo_run(admin, replace(settings), bid)
    assert run_id and admin.execute("SELECT status FROM runs WHERE id = %s", (run_id,)).fetchone()[0] == "completed"
    assert await seed_demo_run(admin, settings, bid) is None


def test_second_run_is_refused_while_one_is_active_and_failed_brief_is_409(env):  # noqa: F811
    client, _ = setup_app(env, None)
    _, _, admin = env
    h = signup(client)
    bid = business(client, h, [("Caprinos", CAPRINOS), ("Papa Johns", PAPA)])
    admin.execute("INSERT INTO runs (business_id, status) VALUES (%s, 'running')", (bid,))
    assert client.post(f"/businesses/{bid}/runs", headers=h).status_code == 409
    rid = admin.execute("SELECT id FROM runs").fetchone()[0]
    admin.execute("UPDATE runs SET status = 'failed', message = 'boom' WHERE id = %s", (rid,))
    r = client.get(f"/runs/{rid}/brief", headers=h)
    assert r.status_code == 409 and "boom" in r.json()["detail"]


async def test_a_hung_run_is_stopped_and_marked_failed(env, monkeypatch):  # noqa: F811
    import asyncio

    from rivalbite.runs import orchestrator
    client, ctx = setup_app(env, None)
    _, _, admin = env
    h = signup(client)
    bid = business(client, h, [("Caprinos", CAPRINOS), ("Papa Johns", PAPA)])
    rid = admin.execute("INSERT INTO runs (business_id, status) VALUES (%s, 'queued') RETURNING id", (bid,)).fetchone()[0]

    async def hang(*a, **k):
        await asyncio.sleep(60)

    monkeypatch.setattr(orchestrator, "_execute", hang)
    monkeypatch.setattr(orchestrator, "RUN_TIMEOUT_SECONDS", 0.2)
    await orchestrator.execute_run(ctx, rid)
    row = admin.execute("SELECT status, message FROM runs WHERE id = %s", (rid,)).fetchone()
    assert row[0] == "failed" and "too long" in row[1]


def test_run_reads_the_owners_prices_from_their_own_menu_when_none_are_saved(env):  # noqa: F811
    client, _ = setup_app(env, None)
    _, _, admin = env
    h = signup(client)
    bid = make_business(client, h, foodpanda_url=EASTERN)["id"]   # no Basket step: no prices entered
    client.put(f"/businesses/{bid}/competitors", headers=h,
               json={"competitors": [{"name": n, "foodpanda_url": u} for n, u in [("Caprinos", CAPRINOS), ("Papa Johns", PAPA)]]})
    assert client.get(f"/businesses/{bid}/basket-prices", headers=h).json() == []
    run_id = client.post(f"/businesses/{bid}/runs", headers=h).json()["id"]
    assert client.get(f"/runs/{run_id}", headers=h).json()["status"] == "completed"
    saved = {p["basket_item_id"]: p for p in client.get(f"/businesses/{bid}/basket-prices", headers=h).json()}
    assert saved["zinger_burger"]["price_pkr"] == 500 and saved["zinger_burger"]["source"] == "foodpanda"
    # a second Run keeps what was saved instead of reading it again
    admin.execute("UPDATE basket_prices SET price_pkr = 777 WHERE basket_item_id = 'zinger_burger'")
    client.post(f"/businesses/{bid}/runs", headers=h)
    again = {p["basket_item_id"]: p for p in client.get(f"/businesses/{bid}/basket-prices", headers=h).json()}
    assert again["zinger_burger"]["price_pkr"] == 777
