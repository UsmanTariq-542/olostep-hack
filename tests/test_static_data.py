from rivalbite.collect.discovery import canonical_restaurant_url
from rivalbite.data.basket import BASKET
from rivalbite.data.service_areas import SERVICE_AREAS


def test_neighbours_exist_and_are_symmetric():
    ids = {a.id for a in SERVICE_AREAS}
    by_id = {a.id: a for a in SERVICE_AREAS}
    assert len(SERVICE_AREAS) == 8 and len(ids) == 8
    for area in SERVICE_AREAS:
        for other in area.neighbours:
            assert other in ids
            assert area.id in by_id[other].neighbours


def test_basket_ids_are_unique_and_cover_what_the_matcher_returns():
    ids = [b.id for b in BASKET]
    assert len(ids) == len(set(ids)) >= 30
    for needed in ("pizza_small", "pizza_medium", "pizza_large", "zinger_burger", "fries", "wings", "drink_1_5l"):
        assert needed in ids


def test_canonical_restaurant_url():
    want = "https://foodpanda.pk/restaurant/xexe/eastern-oven-johar-town"
    for raw in (want, want + "/", want + "/reviews", want + "?srsltid=abc", "https://www.foodpanda.pk/restaurant/XEXE/Eastern-Oven-Johar-Town/"):
        assert canonical_restaurant_url(raw) == want
    for bad in ("https://example.com/restaurant/a/b", "https://foodpanda.pk/chain/cg1yh/caprinos", "https://foodpanda.pk/", "not a url", ""):
        assert canonical_restaurant_url(bad) is None
